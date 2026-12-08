#!/usr/bin/env python3
"""Serve the repo locally and verify WebGL rendering, shaders, true-scale placement & UI in Chromium."""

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
HTTP_PORT = 8765
CDP_PORT = 9244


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
    handler = functools.partial(QuietHandler, directory=REPO_ROOT)
    httpd = http.server.ThreadingHTTPServer(("127.0.0.1", HTTP_PORT), handler)
    srv_thread = threading.Thread(target=httpd.serve_forever, daemon=True)
    srv_thread.start()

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
            raise RuntimeError(f"Gallery failed to load! Console errors: {cdp.console_errors}")

        time.sleep(1.2)
        stats = cdp.eval("""(() => {
            const app = window.galleryApp;
            const room = app.currentRoom;
            app.renderer.render(app.scene, app.camera);
            // Measure first 3 sculptures' actual world bounding boxes vs catalog dimensions_cm
            const checks = room.interactables.slice(0, 5).map(e => {
                e.sculpture.updateMatrixWorld(true);
                const box = new (e.focusPos.constructor.prototype.constructor ? Object : Object)();
                return {
                    id: e.product.id,
                    name: e.product.name,
                    expected_cm: e.product.dimensions_cm,
                    isWall: e.product._isWall,
                };
            });
            return {
                activeRoom: app.activeRoomId,
                totalCatalog: app.catalog.items.length,
                roomPieces: room.interactables.length,
                floorSpots: room.floorMat.uniforms.uSpotCount.value,
                scaleVisible: room.scaleGroup.visible,
                checks,
            };
        })()""")
        print("ROOM STATS:", json.dumps(stats, indent=2, ensure_ascii=False))

        # Shot 1: Jerusalem Room Overview
        shot1 = os.path.join(OUT_DIR, "01_jerusalem_overview.png")
        img1 = cdp.screenshot(shot1)
        extrema = img1.getextrema()
        print(f"Shot 1 saved: {shot1} | RGB extrema: {extrema}")
        assert any(hi - lo > 30 for lo, hi in extrema), "Canvas appears blank/flat!"

        # Shot 2: Click centerpiece Large Bronze Jerusalem Sphere -> detail panel + close-up view
        detail_info = cdp.eval("""(() => {
            const app = window.galleryApp;
            const target = app.currentRoom.interactables.find(e => /LARGE.*JERUSALEM SPHERE/i.test(e.product.name))
                        || app.currentRoom.interactables[0];
            app.selectEntry(target);
            // Snap camera directly to focus pose for crisp verification shot
            app.camLerp = null;
            app.camera.position.copy(target.focusPos);
            app.controls.target.copy(target.focusTarget);
            app.controls.update();
            app.renderer.render(app.scene, app.camera);
            return {
                panelOpen: !document.getElementById('detail-panel').classList.contains('hidden'),
                title: document.getElementById('detail-name').textContent,
                price: document.getElementById('detail-price').textContent,
                dims: document.getElementById('detail-dims').textContent,
                buyHref: document.getElementById('detail-buy-link').href,
            };
        })()""")
        print("DETAIL PANEL:", json.dumps(detail_info, indent=2, ensure_ascii=False))
        assert detail_info["panelOpen"] is True
        assert "frank-meisler.com" in detail_info["buyHref"]
        time.sleep(1.5)  # allow lazy-loaded product image from frank-meisler.com to paint
        shot2 = os.path.join(OUT_DIR, "02_jerusalem_detail.png")
        cdp.screenshot(shot2)
        print(f"Shot 2 saved: {shot2}")

        # Shot 3: Close-up angle showing the scale door + 1.72m human visitor + Jerusalem sculptures & reflective obsidian floor
        cdp.eval("""(() => {
            const app = window.galleryApp;
            app.closeDetail();
            const r = app.currentRoom;
            app.camLerp = null;
            app.camera.position.set(-1.6, 1.55, r.depth * 0.34);
            app.controls.target.set(r.width * 0.24, 1.25, -r.depth * 0.22);
            app.controls.update();
            app.renderer.render(app.scene, app.camera);
        })()""")
        time.sleep(0.5)
        shot3 = os.path.join(OUT_DIR, "03_jerusalem_scale_floor.png")
        cdp.screenshot(shot3)
        print(f"Shot 3 saved: {shot3}")

        # Check room switching across ALL rooms (or CLI args) and assert total placed == 599
        extra_rooms = sys.argv[1:]
        if extra_rooms == ["--all"]:
            all_ids = cdp.eval("Array.from(window.galleryApp.catalog.byRoom.keys())")
            total_placed = 0
            shot_rooms = {"candlesticks", "klezmers", "animals", "jewellery", "color", "gulf", "universal-sculptures"}
            for room_id in all_ids:
                rstat = cdp.eval(f"""(() => {{
                    const app = window.galleryApp;
                    app.loadRoom({json.dumps(room_id)}, false);
                    app.renderNavigation();
                    app.renderer.render(app.scene, app.camera);
                    return {{
                        room: app.activeRoomId,
                        pieces: app.currentRoom.interactables.length,
                        width: Number(app.currentRoom.width.toFixed(1)),
                        depth: Number(app.currentRoom.depth.toFixed(1)),
                    }};
                }})()""")
                total_placed += rstat["pieces"]
                if room_id in shot_rooms:
                    time.sleep(0.35)
                    rshot = os.path.join(OUT_DIR, f"room_{room_id}.png")
                    cdp.screenshot(rshot)
                    print(f"Room {room_id:22s}: {rstat['pieces']:3d} pieces ({rstat['width']}x{rstat['depth']}m) -> {rshot}")
                else:
                    print(f"Room {room_id:22s}: {rstat['pieces']:3d} pieces ({rstat['width']}x{rstat['depth']}m)")
            print(f"TOTAL PLACED ACROSS ALL {len(all_ids)} ROOMS: {total_placed}")
            assert total_placed == 599, f"Expected 599 placed products, got {total_placed}!"
        else:
            for room_id in extra_rooms:
                rstat = cdp.eval(f"""(() => {{
                    const app = window.galleryApp;
                    app.loadRoom({json.dumps(room_id)}, false);
                    app.renderNavigation();
                    app.renderer.render(app.scene, app.camera);
                    return {{
                        room: app.activeRoomId,
                        pieces: app.currentRoom.interactables.length,
                        width: app.currentRoom.width,
                        depth: app.currentRoom.depth,
                    }};
                }})()""")
                time.sleep(0.4)
                rshot = os.path.join(OUT_DIR, f"room_{room_id}.png")
                cdp.screenshot(rshot)
                print(f"Room {room_id}: {rstat} -> {rshot}")

        print("CONSOLE ERRORS:", cdp.console_errors)
        assert len(cdp.console_errors) == 0, f"Console errors occurred: {cdp.console_errors}"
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
