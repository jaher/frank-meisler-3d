#!/usr/bin/env python3
"""
Verify any Blender-rebuilt gallery room in headless Chromium via CDP:
- Zero console errors, zero uncaught exceptions, zero failed asset/GLB network loads
- Every single product in the room loads its real Blender .glb model (glbLoaded === true)
- Captures overview + close-up hero sculpture + wall art + folio screenshots for visual inspection
"""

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
SCRATCH_ROOT = "/home/agy/.gemini/antigravity-cli/brain/3d0aa490-e7c6-4bee-9728-4d2e8228cf45/scratch/browser_shots"
HTTP_PORT = 8771
CDP_PORT = 9251


class QuietHandler(http.server.SimpleHTTPRequestHandler):
    def log_message(self, fmt, *args):
        pass


class TinyCDP:
    def __init__(self, ws_url):
        rest = ws_url.replace("ws://", "")
        hostport, path = rest.split("/", 1)
        host, port = hostport.split(":")
        self.sock = socket.create_connection((host, int(port)), timeout=180)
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
        self.network_errors = []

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
            m = msg.get("method")
            if m == "Runtime.exceptionThrown":
                self.console_errors.append(str(msg.get("params", {}))[:320])
            elif m == "Runtime.consoleAPICalled":
                p = msg.get("params", {})
                if p.get("type") == "error":
                    self.console_errors.append(str(p.get("args", []))[:320])
            elif m == "Network.loadingFailed":
                p = msg.get("params", {})
                if not p.get("canceled"):
                    self.network_errors.append(str(p)[:240])
            elif m == "Network.responseReceived":
                resp = msg.get("params", {}).get("response", {})
                status = resp.get("status", 200)
                if status >= 400:
                    self.network_errors.append(f"HTTP {status}: {resp.get('url')}")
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
    room_id = sys.argv[1] if len(sys.argv) > 1 else "jerusalem"
    out_dir = os.path.join(SCRATCH_ROOT, room_id)
    os.makedirs(out_dir, exist_ok=True)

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
        cdp.call("Network.enable")
        cdp.call("Emulation.setDeviceMetricsOverride", {
            "width": 1280, "height": 800, "deviceScaleFactor": 1, "mobile": False
        })
        cdp.call("Page.navigate", {"url": f"http://127.0.0.1:{HTTP_PORT}/?room={room_id}"})

        loaded = False
        for _ in range(120):
            st = cdp.eval("""(() => {
                const app = window.galleryApp;
                if (!app || !app.isLoaded || !app.currentRoom) return null;
                const list = app.currentRoom.interactables || [];
                const glbDone = list.filter(e => e.sculpture && e.sculpture.userData && e.sculpture.userData.glbLoaded).length;
                return { total: list.length, glbDone, modelsLoaded: Boolean(app.currentRoom.modelsLoaded) };
            })()""")
            if st and st["modelsLoaded"] and st["glbDone"] == st["total"] and st["total"] > 0:
                loaded = True
                print(f"ROOM '{room_id}' LOADED: {st['glbDone']}/{st['total']} GLB models verified!")
                break
            time.sleep(0.4)
        if not loaded:
            raise RuntimeError(f"Room '{room_id}' failed to finish loading GLBs! console={cdp.console_errors} net={cdp.network_errors}")

        time.sleep(0.6)

        # 0. STRICT 100% PBR AUDIT across the entire live Three.js scene graph!
        pbr_audit = cdp.eval("""(() => {
            const app = window.galleryApp;
            const nonPbr = [];
            let pbrStandard = 0;
            let pbrPhysical = 0;
            let meshesWithMaps = 0;
            let totalMeshes = 0;
            app.scene.traverse((obj) => {
                if (!obj.isMesh && !obj.isPoints && !obj.isLine) return;
                totalMeshes++;
                const mats = Array.isArray(obj.material) ? obj.material : [obj.material];
                for (const m of mats) {
                    if (!m) continue;
                    if (m.isMeshPhysicalMaterial) pbrPhysical++;
                    else if (m.isMeshStandardMaterial) pbrStandard++;
                    else nonPbr.push({ obj: obj.name || obj.type, matType: m.type, matName: m.name || '' });
                    if (m.map || m.normalMap || m.roughnessMap) meshesWithMaps++;
                }
            });
            return { totalMeshes, pbrStandard, pbrPhysical, meshesWithMaps, nonPbr };
        })()""")
        print("PBR SCENE AUDIT:", json.dumps(pbr_audit))
        assert len(pbr_audit["nonPbr"]) == 0, f"Found non-PBR materials in scene: {pbr_audit['nonPbr']}"

        # 1. Entrance wide hall view
        cdp.eval("window.galleryApp.renderer.render(window.galleryApp.scene, window.galleryApp.camera);")
        p1 = os.path.join(out_dir, "01_entrance.png")
        cdp.screenshot(p1)
        print("Saved:", p1)

        # 2. Capture close-up shots of up to 4 distinct hero pieces (non-Russian EN uniques, including a wall piece if present)
        picks = cdp.eval("""(() => {
            const list = window.galleryApp.currentRoom.interactables;
            const en = list.filter(e => !e.product._isRussian);
            const plinths = en.filter(e => !e.product._isWall);
            const walls = en.filter(e => e.product._isWall);
            const out = [];
            if (plinths.length > 0) out.push({ idx: list.indexOf(plinths[0]), tag: 'hero1_' + plinths[0].product.sku });
            if (plinths.length > 3) out.push({ idx: list.indexOf(plinths[Math.floor(plinths.length * 0.35)]), tag: 'hero2_' + plinths[Math.floor(plinths.length * 0.35)].product.sku });
            if (plinths.length > 6) out.push({ idx: list.indexOf(plinths[Math.floor(plinths.length * 0.72)]), tag: 'hero3_' + plinths[Math.floor(plinths.length * 0.72)].product.sku });
            if (walls.length > 0) out.push({ idx: list.indexOf(walls[0]), tag: 'wall_' + walls[0].product.sku });
            if (walls.length > 1) out.push({ idx: list.indexOf(walls[1]), tag: 'wall2_' + walls[1].product.sku });
            return out;
        })()""")

        for k, pk in enumerate(picks, start=2):
            cdp.eval(f"""(() => {{
                const app = window.galleryApp;
                const entry = app.currentRoom.interactables[{pk['idx']}];
                app.walkthrough.teleportTo(entry.focusPos, entry.focusTarget);
                app.renderer.render(app.scene, app.camera);
            }})()""")
            time.sleep(0.25)
            path = os.path.join(out_dir, f"{k:02d}_{pk['tag']}.png")
            cdp.screenshot(path)
            print("Saved:", path)

        # 2b. Mezzanine Overlook & Mezzanine Close-up Detail + 3D Folio Lectern screenshots
        cdp.eval("""(() => {
            const app = window.galleryApp;
            const ms = app.currentRoom.mezzanineSpawn;
            app.walkthrough.teleportTo(ms.pos, ms.target);
            app.renderer.render(app.scene, app.camera);
        })()""")
        time.sleep(0.35)
        p_mezz = os.path.join(out_dir, "07_mezzanine_overview.png")
        cdp.screenshot(p_mezz)
        print("Saved:", p_mezz)

        cdp.eval("""(() => {
            const app = window.galleryApp;
            const md = app.currentRoom.mezzanineDetailPose;
            app.walkthrough.teleportTo(md.pos, md.target);
            app.renderer.render(app.scene, app.camera);
        })()""")
        time.sleep(0.35)
        p_mezz_d = os.path.join(out_dir, "08_mezzanine_detail.png")
        cdp.screenshot(p_mezz_d)
        print("Saved:", p_mezz_d)

        # 3D PBR Folio Lectern & South Mezzanine rear wall (fluted oak + travertine + bench + lectern)
        cdp.eval("""(() => {
            const app = window.galleryApp;
            const d = app.currentRoom.depth;
            app.walkthrough.teleportTo(
                new app.camera.position.constructor(0.45, 3.12 + 1.56, d * 0.5 - 2.15),
                new app.camera.position.constructor(-1.15, 3.12 + 1.05, d * 0.5 - 1.35)
            );
            app.renderer.render(app.scene, app.camera);
        })()""")
        time.sleep(0.30)
        p_lectern = os.path.join(out_dir, "09_mezzanine_lectern_wall.png")
        cdp.screenshot(p_lectern)
        print("Saved:", p_lectern)

        # 3. Verify Single-Tap Zoom (zooms in, specs closed) -> Second Tap opens Specs Folio!
        tap_check = cdp.eval("""(() => {
            const app = window.galleryApp;
            const entry = app.currentRoom.interactables[0];
            app.clearZoom({ instant: true });
            app.walkthrough.setRoom(app.currentRoom);
            // Tap 1: zoom in close without opening specs folio
            app.handleSculptureTap(entry);
            for (let i = 0; i < 45; i++) {
                app.walkthrough.update(0.03);
                app.camera.fov += (app.targetFov - app.camera.fov) * 0.25;
                app.camera.updateProjectionMatrix();
            }
            const zoomState = {
                focused: app.focusedEntry === entry,
                fovZoomed: Number(app.camera.fov.toFixed(1)),
                folioOpenAfterSingleTap: app.folio.isOpen,
            };
            app.renderer.render(app.scene, app.camera);
            return zoomState;
        })()""")
        print("SINGLE-TAP ZOOM CHECK:", tap_check)
        assert tap_check["focused"] is True
        assert tap_check["fovZoomed"] < 46.0
        assert tap_check["folioOpenAfterSingleTap"] is False
        p_zoom = os.path.join(out_dir, "98_tap_zoom.png")
        cdp.screenshot(p_zoom)
        print("Saved:", p_zoom)

        # Tap 2 on the same item -> opens Specs Folio immediately (or after brief arrival glide)!
        dbl_check = cdp.eval("""(() => {
            const app = window.galleryApp;
            const entry = app.currentRoom.interactables[0];
            app.handleSculptureTap(entry);
            for (let i = 0; i < 30 && !app.folio.isOpen; i++) {
                app.walkthrough.update(0.05);
            }
            return {
                folioOpenAfterDoubleTap: app.folio.isOpen,
                title: document.getElementById('folio-name').textContent,
                dims: document.getElementById('folio-dims').textContent,
            };
        })()""")
        print("DOUBLE-TAP SPECS CHECK:", dbl_check)
        assert dbl_check["folioOpenAfterDoubleTap"] is True
        time.sleep(0.8)
        p_fol = os.path.join(out_dir, "99_folio.png")
        cdp.screenshot(p_fol)
        print("Saved:", p_fol)

        print("CONSOLE ERRORS:", cdp.console_errors)
        print("NETWORK ERRORS:", cdp.network_errors)
        assert len(cdp.console_errors) == 0, f"Console errors: {cdp.console_errors}"
        assert len(cdp.network_errors) == 0, f"Network errors: {cdp.network_errors}"
        cdp.close()
        print(f"ROOM '{room_id}' BROWSER VERIFICATION PASSED (0 ERRORS)!")
    finally:
        httpd.shutdown()
        chrome.terminate()
        try:
            chrome.wait(timeout=5)
        except Exception:
            chrome.kill()


if __name__ == "__main__":
    main()
