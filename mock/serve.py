#!/usr/bin/env python3
"""Same-origin server for the mk-live-quest mock cockpit.

Serves the mock page at / and proxies the kart MJPEG stream at
/video.mjpg from the mk-live web service on 127.0.0.1:9000.
Same-origin matters: a cross-origin MJPEG <img> taints the 2D canvas,
and WebGL texImage2D then throws a SecurityError, so the VR quad
never renders. The drive WebSocket needs no proxy (WebSocket has no
same-origin restriction), so only the video is proxied.
"""
import http.client
import os
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

HERE = os.path.dirname(os.path.abspath(__file__))
UPSTREAM_HOST = "127.0.0.1"
UPSTREAM_PORT = 9000


class Handler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"

    def log_message(self, fmt, *args):
        pass  # keep the log file clean; errors surface via the page debug panel

    def _send_file(self, path, content_type):
        try:
            with open(path, "rb") as f:
                data = f.read()
        except OSError:
            self.send_error(404)
            return
        self.send_response(200)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self):
        if self.path == "/" or self.path.startswith("/?") or self.path.startswith("/index.html"):
            self._send_file(os.path.join(HERE, "index.html"), "text/html; charset=utf-8")
            return
        if self.path.startswith("/video.mjpg"):
            self._proxy_mjpeg()
            return
        if self.path.startswith("/status"):
            self._proxy_status()
            return
        if self.path.startswith("/backdrop"):
            self._send_file(os.path.join(HERE, "backdrop.webp"), "image/webp")
            return
        self.send_error(404)

    def _proxy_status(self):
        # Same-origin relay of mk-live's /api/status (kart battery,
        # signal, character; video latency) for the VR HUD.
        conn = http.client.HTTPConnection(UPSTREAM_HOST, UPSTREAM_PORT, timeout=5)
        try:
            conn.request("GET", "/api/status")
            resp = conn.getresponse()
            data = resp.read()
            self.send_response(resp.status)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(data)))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(data)
        except Exception:
            self.send_error(502, "status upstream unavailable")
        finally:
            try:
                conn.close()
            except Exception:
                pass

    def _proxy_mjpeg(self):
        conn = http.client.HTTPConnection(UPSTREAM_HOST, UPSTREAM_PORT, timeout=10)
        try:
            conn.request("GET", "/worker/video.mjpg")
            resp = conn.getresponse()
            if resp.status != 200:
                self.send_error(502, "upstream video status %s" % resp.status)
                return
            self.send_response(200)
            self.send_header("Content-Type", resp.getheader("Content-Type", "multipart/x-mixed-replace"))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            while True:
                chunk = resp.read(16384)
                if not chunk:
                    break
                self.wfile.write(chunk)
                self.wfile.flush()
        except (BrokenPipeError, ConnectionResetError):
            pass  # browser navigated away mid-stream; normal
        except Exception:
            pass  # upstream hiccup; the page's img will retry on reload
        finally:
            try:
                conn.close()
            except Exception:
                pass


if __name__ == "__main__":
    ThreadingHTTPServer(("0.0.0.0", 9002), Handler).serve_forever()
