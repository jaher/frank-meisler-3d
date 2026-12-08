#!/usr/bin/env python3
"""Serve the repo locally and verify first-person walkthrough, collisions, mobile joystick & folio in Chromium."""

import base64
import functools
import http.server
import io
import json
import os
import socket
import struct
import subprocess
import sys
import threading
import time
import urllib.request
from PIL import Image

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT_DIR = "/home/agy/.gemini/antigravity-cli/brain/b27b99cd-4939-41ec-bbcb-a933d0d050fe/scratch/verify_shots"
HTTP_PORT = 8766
CDP_PORT = 9245


class QuietHandler(http.server.SimpleHTTPRequestHandler):
    def log_message(self, fmt, *args):
        pass


class TinyCDP:
    def __init__(self, ws_url):
        rest = ws_url.replace("ws://", "")
        hostport, path = rest.split("/", 1)
        host, port = hostport.split(":")
        self.sock = socket.create_connection((host, int(port)), timeout=45)
        key = base64.b64encode(os.urandom(16)).decode()
        req = (
            f"GET /{path} HTTP/1.1\r\n"
            f"Host: {hostport}\r\n"
            f"Upgrade: websocket\r\n"
            f"Connection: Upgrade\r\n"
            f"Sec-WebSocket-Key: {key}\r\n"
            f"Sec-WebSocket-Version: 13\r\n\r\n"
        )
        self.sock.sendall(req.encode())
        buf = b""
        while b"\r\n\r\n" not in buf:
            buf += self.sock.recv(4096)
        self.buf = buf.split(b"\r\n\r\n", 1)[1]
        self.msg_id = 0
        self.console_errors = []

    def _recv_exact(self, n):
        while len(self.buf) < n:
            chunk = self.sock.recv(65536)
            if not chunk:
                raise EOFError("WS closed")
            self.buf += chunk
        out, self.buf = self.buf[:n], self.buf[n:]
        return out

    def _recv_message(self):
        chunks, msg_op = [], None
        while True:
            hdr = self._recv_exact(2)
            fin, op = bool(hdr[0] & 0x80), hdr[0] & 0x0F
            masked, length = bool(hdr[1] & 0x80), hdr[1] & 0x7F
            if length == 126:
                length = struct.unpack("!H", self._recv_exact(2))[0]
            elif length == 127:
                length = struct.unpack("!Q", self._recv_exact(8))[0]
            mask = self._recv_exact(4) if masked else None
            payload = self._recv_exact(length)
            if mask:
                payload = bytes(b ^ mask[i % 4] for i, b in enumerate(payload))
            if op == 8:
                raise EOFError("WS closed")
            if op == 9:
                continue
            if op != 0:
                msg_op = op
            chunks.append(payload)
            if fin:
                return msg_op, b"".join(chunks)

    def _send_text(self, text):
        data = text.encode("utf-8")
        mask = os.urandom(4)
        header = bytearray([0x81])
        n = len(data)
        if n < 126:
            header.append(0x80 | n)
        elif n < 65536:
            header.append(0x80 | 126)
            header.extend(struct.pack("!H", n))
        else:
            header.append(0x80 | 127)
            header.extend(struct.pack("!Q", n))
        header.extend(mask)
        self.sock.sendall(bytes(header) + bytes(b ^ mask[i % 4] for i, b in enumerate(data)))

    def call(self, method, params=None):
        self.msg_id += 1
        cid = self.msg_id
        self._send_text(json.dumps({"id": cid, "method": method, "params": params or {}}))
        while True:
            op, payload = self._recv_message()
            if op != 1:
                continue
            msg = json.loads(payload.decode("utf-8"))
            if msg.get("method") == "Runtime.exceptionThrown":
                self.console_errors.append(str(msg.get("params", {}))[:300])
            elif msg.get("method") == "Runtime.consoleAPICalled":
                p = msg.get("params", {})
                if p.get("type") == "error":
                    self.console_errors.append(str(p.get("args", []))[:300])
            if msg.get("id") == cid:
                if "error" in msg:
                    raise RuntimeError(f"CDP error for {method}: {msg['error']}")
                return msg.get("result", {})

    def eval(self, expr):
        r = self.call("Runtime.evaluate", {"expression": expr, "returnByValue": True})
        if "exceptionDetails" in r:
            raise RuntimeError(f"JS exception: {r['exceptionDetails']}")
        return r.get("result", {}).get("value")

    def screenshot(self, path):
        r = self.call("Page.captureScreenshot", {"format": "png"})
        img = Image.open(io.BytesIO(base64.b64decode(r["data"]))).convert("RGB")
        img.save(path, "PNG")
        return img

    def close(self):
        self.sock.close()


def main():
    os.makedirs(OUT_DIR, exist_ok=True)
    mode = sys.argv[1] if len(sys.argv) > 1 else "walkthrough"

    handler = functools.partial(QuietHandler, directory=REPO_ROOT)
    httpd = http.server.ThreadingHTTPServer(("127.0.0.1", HTTP_PORT), handler)
    threading.Thread(target=httpd.serve_forever, daemon=True).start()

    chrome = subprocess.Popen(
        [
            "chromium",
            "--headless",
            "--no-sandbox",
            "--use-gl=angle",
            "--use-angle=swiftshader",
            "--enable-unsafe-swiftshader",
            "--ignore-gpu-blocklist",
            "--window-size=1280,800",
            f"--remote-debugging-port={CDP_PORT}",
            "about:blank",
        ],
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )

    try:
        ws_url = None
        for _ in range(50):
            try:
                with urllib.request.urlopen(f"http://127.0.0.1:{CDP_PORT}/json/list", timeout=2) as resp:
                    for pg in json.loads(resp.read().decode()):
                        if pg.get("type") == "page" and pg.get("webSocketDebuggerUrl"):
                            ws_url = pg["webSocketDebuggerUrl"]
                            break
                if ws_url:
                    break
            except Exception:
                time.sleep(0.2)
        if not ws_url:
            raise RuntimeError("Could not connect to Chromium CDP")

        cdp = TinyCDP(ws_url)
        cdp.call("Page.enable")
        cdp.call("Runtime.enable")
        cdp.call("Emulation.setDeviceMetricsOverride", {
            "width": 1280, "height": 800, "deviceScaleFactor": 1, "mobile": False
        })
        cdp.call("Page.navigate", {"url": f"http://127.0.0.1:{HTTP_PORT}/"})

        loaded = False
        for _ in range(80):
            if cdp.eval("Boolean(window.galleryApp && window.galleryApp.isLoaded)"):
                loaded = True
                break
            time.sleep(0.4)
        if not loaded:
            raise RuntimeError(f"Gallery failed to load! Errors: {cdp.console_errors}")
        time.sleep(0.8)

        # 1. Entrance View Down Main Hall
        spawn_info = cdp.eval("""(() => {
            const app = window.galleryApp;
            app.renderer.render(app.scene, app.camera);
            return {
                pos: [Number(app.camera.position.x.toFixed(2)), Number(app.camera.position.y.toFixed(2)), Number(app.camera.position.z.toFixed(2))],
                colliders: app.currentRoom.colliders.length,
                roomPieces: app.currentRoom.interactables.length,
                totalCatalog: app.catalog.items.length,
            };
        })()""")
        print("ENTRANCE SPAWN:", spawn_info)
        assert abs(spawn_info["pos"][1] - 1.64) < 0.05, "Should spawn at human eye height 1.64m"
        assert spawn_info["colliders"] >= 20, "Should have plinth + visitor colliders"
        shot_ent = os.path.join(OUT_DIR, "01_fp_entrance.png")
        cdp.screenshot(shot_ent)
        print("Saved:", shot_ent)

        # 2. Verify WASD Walking + Plinth Collision + Wall Collision
        col_test = cdp.eval("""(() => {
            const app = window.galleryApp;
            const wt = app.walkthrough;
            const startZ = wt.pos.z;
            // Walk forward 20 steps via moveByInput
            for (let i = 0; i < 20; i++) wt.moveByInput(1, 0, 0.05);
            const afterWalkZ = wt.pos.z;

            // Attempt to walk straight into the first plinth collider center
            const plinth = app.currentRoom.colliders.find(c => c.productId);
            const px = (plinth.minX + plinth.maxX) * 0.5;
            const pz = (plinth.minZ + plinth.maxZ) * 0.5;
            wt.pos.set(px, 1.64, plinth.maxZ + 0.55);
            wt.yaw = 0;
            let hitPlinth = false;
            for (let i = 0; i < 40; i++) {
                if (wt.moveByInput(1, 0, 0.05)) hitPlinth = true;
            }
            const insidePlinth = (wt.pos.x > plinth.minX && wt.pos.x < plinth.maxX && wt.pos.z > plinth.minZ && wt.pos.z < plinth.maxZ);

            // Attempt to walk straight through the north wall
            wt.pos.set(0, 1.64, app.currentRoom.bounds.minZ + 0.5);
            wt.yaw = 0;
            let hitWall = false;
            for (let i = 0; i < 40; i++) {
                if (wt.moveByInput(1, 0, 0.05)) hitWall = true;
            }
            const stayedInsideWall = wt.pos.z >= app.currentRoom.bounds.minZ;

            // Return to entrance cleanly
            wt.setRoom(app.currentRoom);
            app.renderer.render(app.scene, app.camera);
            return {
                walkedForward: afterWalkZ < startZ - 1.0,
                hitPlinth,
                insidePlinth,
                hitWall,
                stayedInsideWall,
            };
        })()""")
        print("COLLISION & WALK TEST:", col_test)
        assert col_test["walkedForward"] is True
        assert col_test["hitPlinth"] is True and col_test["insidePlinth"] is False
        assert col_test["hitWall"] is True and col_test["stayedInsideWall"] is True

        # 3. Verify Room-Jump Menu
        jump_info = cdp.eval("""(() => {
            document.getElementById('btn-room-jump').click();
            const menu = document.getElementById('room-jump-menu');
            const count = menu.querySelectorAll('.jump-room-item').length;
            return { open: !menu.classList.contains('hidden'), roomsInMenu: count };
        })()""")
        print("ROOM-JUMP MENU:", jump_info)
        assert jump_info["open"] is True and jump_info["roomsInMenu"] == 14
        shot_jump = os.path.join(OUT_DIR, "02_fp_room_jump.png")
        cdp.screenshot(shot_jump)
        print("Saved:", shot_jump)
        cdp.eval("window.galleryApp.closeRoomJumpMenu();")

        # 4. Verify Click-a-Product Camera Glide -> Illuminated Folio Opens After Framing
        walkup_info = cdp.eval("""(() => {
            const app = window.galleryApp;
            const target = app.currentRoom.interactables.find(e => /LARGE BRONZE JERUSALEM SPHERE/i.test(e.product.name))
                        || app.currentRoom.interactables[0];
            const distBefore = app.walkthrough.pos.distanceTo(target.focusPos);
            app.selectEntry(target);
            const glideActiveRightAfterClick = Boolean(app.walkthrough.glide);
            const folio = document.getElementById('product-folio-modal');
            const openBeforeGlideEnds = folio.classList.contains('open');
            // Step the camera glide smoothly to arrival
            for (let i = 0; i < 60; i++) app.walkthrough.update(0.03);
            const distAfter = app.walkthrough.pos.distanceTo(target.focusPos);
            app.renderer.render(app.scene, app.camera);
            return {
                distBefore: Number(distBefore.toFixed(2)),
                distAfter: Number(distAfter.toFixed(2)),
                glideActiveRightAfterClick,
                openBeforeGlideEnds,
                modalOpen: folio.classList.contains('open'),
                category: document.getElementById('folio-category').textContent,
                sku: document.getElementById('folio-sku').textContent,
                title: document.getElementById('folio-name').textContent,
                price: document.getElementById('folio-price').textContent,
                dimsCm: document.getElementById('folio-dims').textContent,
                dimsIn: document.getElementById('folio-dims-in').textContent,
                buyHref: document.getElementById('folio-buy-link').href,
            };
        })()""")
        print("WALK-UP & FOLIO:", json.dumps(walkup_info, indent=2, ensure_ascii=False))
        assert walkup_info["glideActiveRightAfterClick"] is True
        assert walkup_info["openBeforeGlideEnds"] is False, "Folio should wait for camera glide to frame piece!"
        assert walkup_info["distAfter"] < 0.08
        assert walkup_info["modalOpen"] is True
        assert "cm" in walkup_info["dimsCm"] and "″" in walkup_info["dimsIn"]
        assert "frank-meisler.com" in walkup_info["buyHref"]
        time.sleep(1.5)
        shot_modal = os.path.join(OUT_DIR, "03_folio_open.png")
        cdp.screenshot(shot_modal)
        print("Saved:", shot_modal)

        # Verify Esc closes folio cleanly & returns to room
        esc_closed = cdp.eval("""(() => {
            window.dispatchEvent(new KeyboardEvent('keydown', { key: 'Escape' }));
            const folio = document.getElementById('product-folio-modal');
            return { closed: !folio.classList.contains('open'), walkReEnabled: window.galleryApp.walkthrough.enabled };
        })()""")
        print("ESC CLOSES FOLIO:", esc_closed)
        assert esc_closed["closed"] is True and esc_closed["walkReEnabled"] is True

        # Verify ✕ button closes folio cleanly too
        x_closed = cdp.eval("""(() => {
            const app = window.galleryApp;
            const target = app.currentRoom.interactables[1];
            app.selectEntry(target, { instant: true });
            const wasOpen = document.getElementById('product-folio-modal').classList.contains('open');
            document.getElementById('folio-close').click();
            const isClosed = !document.getElementById('product-folio-modal').classList.contains('open');
            return { wasOpen, isClosed };
        })()""")
        print("X BUTTON CLOSES FOLIO:", x_closed)
        assert x_closed["wasOpen"] is True and x_closed["isClosed"] is True

        # 5. Verify Mobile Viewport Virtual Joystick + Drag Look
        cdp.call("Emulation.setDeviceMetricsOverride", {
            "width": 390, "height": 844, "deviceScaleFactor": 2, "mobile": True
        })
        time.sleep(0.4)
        mob_info = cdp.eval("""(() => {
            const app = window.galleryApp;
            window.dispatchEvent(new Event('resize'));
            app.walkthrough.setRoom(app.currentRoom);
            const joy = document.getElementById('mobile-joystick');
            const visible = getComputedStyle(joy).display !== 'none';
            const z0 = app.walkthrough.pos.z;
            app.walkthrough.setJoystick(0, -1);
            for (let i = 0; i < 15; i++) app.walkthrough.update(0.05);
            app.walkthrough.setJoystick(0, 0);
            const z1 = app.walkthrough.pos.z;
            app.renderer.render(app.scene, app.camera);
            return { joystickVisible: visible, movedForward: z1 < z0 - 0.8 };
        })()""")
        print("MOBILE JOYSTICK TEST:", mob_info)
        assert mob_info["joystickVisible"] is True and mob_info["movedForward"] is True
        shot_mob = os.path.join(OUT_DIR, "04_fp_mobile_joystick.png")
        cdp.screenshot(shot_mob)
        print("Saved:", shot_mob)

        # Also capture mobile folio screenshot
        cdp.eval("""(() => {
            const app = window.galleryApp;
            const target = app.currentRoom.interactables[0];
            app.selectEntry(target, { instant: true });
        })()""")
        time.sleep(0.8)
        shot_mob_folio = os.path.join(OUT_DIR, "05_folio_mobile.png")
        cdp.screenshot(shot_mob_folio)
        print("Saved:", shot_mob_folio)

        print("CONSOLE ERRORS:", cdp.console_errors)
        assert len(cdp.console_errors) == 0, f"Console errors: {cdp.console_errors}"
        cdp.close()
        print("ALL BROWSER CHECKS PASSED!")
    finally:
        httpd.shutdown()
        chrome.terminate()
        try:
            chrome.wait(timeout=5)
        except Exception:
            chrome.kill()


if __name__ == "__main__":
    main()
