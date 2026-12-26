"""Screenshot a local 3D web page from fixed camera angles.

    python3 screenshot.py page/ --out shots/ --views 4
    python3 screenshot.py page/ --out shots/ --scroll 0,0.5,1
    python3 screenshot.py http://localhost:8000 --out shot.png --width 1440 --height 900

Serves the directory over HTTP (ES modules and .glb fetch do not work from
file://), waits for `window.__ready`, optionally calls `window.setView(az, el)`
for each angle, and prints console errors so a black canvas is diagnosable.

Requires: playwright (pip) with a browser. System Chrome is used when present.
"""

import argparse
import functools
import http.server
import json
import os
import socketserver
import subprocess
import sys
import threading
import urllib.parse

try:
    from playwright.sync_api import sync_playwright
except ImportError:
    sys.exit("Playwright not available: %s -m pip install playwright" % sys.executable)

MIME = {".glb": "model/gltf-binary", ".gltf": "model/gltf+json", ".js": "text/javascript",
        ".mjs": "text/javascript", ".css": "text/css", ".wasm": "application/wasm",
        ".hdr": "application/octet-stream", ".ktx2": "image/ktx2", ".png": "image/png",
        ".jpg": "image/jpeg", ".webp": "image/webp"}


class Handler(http.server.SimpleHTTPRequestHandler):
    extensions_map = {**http.server.SimpleHTTPRequestHandler.extensions_map, **MIME}

    def log_message(self, *args):
        pass


def serve(directory):
    handler = functools.partial(Handler, directory=directory)
    httpd = socketserver.ThreadingTCPServer(("127.0.0.1", 0), handler)
    httpd.daemon_threads = True
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    return httpd, httpd.server_address[1]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("path", help="directory, html file, or http(s) URL")
    ap.add_argument("--out", default="shot.png", help="output png, or directory when --views > 1")
    ap.add_argument("--width", type=int, default=1440)
    ap.add_argument("--height", type=int, default=900)
    ap.add_argument("--scale", type=float, default=2, help="device scale factor; lower to 1 for heavy WebGL pages")
    ap.add_argument("--views", type=int, default=1, help="number of fixed angles to capture")
    ap.add_argument("--scroll", default=None,
                    help="comma-separated page scroll fractions, e.g. 0,0.33,0.66,1")
    ap.add_argument("--azimuths", default="-35,55,145,250")
    ap.add_argument("--elevation", type=float, default=12)
    ap.add_argument("--distance", type=float, default=3.4)
    ap.add_argument("--settle", type=int, default=350, help="ms to wait after each setView")
    ap.add_argument("--timeout", type=int, default=45000)
    ap.add_argument("--full", action="store_true", help="full page instead of viewport")
    ap.add_argument("--no-sheet", action="store_true")
    args = ap.parse_args()

    httpd = None
    target = args.path
    if os.path.isdir(target):
        target = os.path.join(target, "index.html")
    if os.path.isfile(target):
        root = os.path.dirname(os.path.abspath(target))
        httpd, port = serve(root)
        rel = os.path.basename(os.path.abspath(target))
        url = "http://127.0.0.1:%d/%s" % (port, urllib.parse.quote(rel))
    else:
        url = target

    errors, logs = [], []
    paths = []
    try:
        with sync_playwright() as p:
            # Metal exists on macOS only. Elsewhere Chrome picks its own backend, and may fall
            # back to software WebGL on a machine without a graphics card.
            backend = "--use-angle=metal" if sys.platform == "darwin" else "--enable-unsafe-swiftshader"
            launch = dict(args=[backend, "--enable-webgl", "--ignore-gpu-blocklist"])
            try:
                browser = p.chromium.launch(channel="chrome", **launch)
            except Exception:
                browser = p.chromium.launch(**launch)
            try:
                page = browser.new_page(viewport={"width": args.width, "height": args.height},
                                        device_scale_factor=args.scale)
                page.on("console", lambda m: (logs.append(m.text),
                                              errors.append(m.text) if m.type == "error" else None))
                page.on("pageerror", lambda e: errors.append(str(e)))
                page.goto(url, wait_until="load", timeout=args.timeout)
                try:
                    page.wait_for_function("window.__ready === true", timeout=args.timeout)
                except Exception:
                    errors.append("window.__ready never became true (page may not have rendered)")
                page.wait_for_timeout(600)

                if args.scroll:
                    fracs = [float(x) for x in args.scroll.split(",")]
                    os.makedirs(args.out, exist_ok=True)
                    for i, f in enumerate(fracs):
                        page.evaluate(
                            "(f) => { const m = document.documentElement.scrollHeight - innerHeight;"
                            " window.scrollTo(0, m * f); }", f)
                        page.wait_for_timeout(args.settle)
                        pth = os.path.join(args.out, "scroll_%d.png" % i)
                        page.screenshot(path=pth, full_page=False)
                        paths.append(pth)
                elif args.views > 1:
                    azimuths = [float(a) for a in args.azimuths.split(",")][: args.views]
                    os.makedirs(args.out, exist_ok=True)
                    for i, az in enumerate(azimuths):
                        try:
                            page.evaluate("([az,el,d]) => window.setView && window.setView(az,el,d)",
                                          [az, args.elevation, args.distance])
                        except Exception as e:
                            errors.append("setView failed: %s" % e)
                        page.wait_for_timeout(args.settle)
                        pth = os.path.join(args.out, "view_%d.png" % i)
                        page.screenshot(path=pth, full_page=args.full)
                        paths.append(pth)
                else:
                    os.makedirs(os.path.dirname(os.path.abspath(args.out)) or ".", exist_ok=True)
                    page.screenshot(path=args.out, full_page=args.full)
                    paths.append(os.path.abspath(args.out))
            finally:
                browser.close()
    finally:
        if httpd is not None:
            httpd.shutdown()

    print(json.dumps({"url": url, "shots": paths, "errors": errors[:12]}, indent=2))

    if len(paths) > 1 and not args.no_sheet:
        sheet = os.path.join(args.out, "sheet.png")
        script = os.path.join(os.path.dirname(os.path.abspath(__file__)), "contact_sheet.py")
        subprocess.run([sys.executable, script, "--out", sheet, "--", *paths], check=True)


if __name__ == "__main__":
    main()
