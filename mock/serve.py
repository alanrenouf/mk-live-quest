#!/usr/bin/env python3
"""Same-origin server for the mk-live-quest mock cockpit.

Serves the mock page at / and proxies the kart MJPEG stream at
/video.mjpg from the mk-live web service on 127.0.0.1:9000.
Same-origin matters: a cross-origin MJPEG <img> taints the 2D canvas,
and WebGL texImage2D then throws a SecurityError, so the VR quad
never renders. /status relays mk-live's /api/status the same way.

/ws relays the drive WebSocket to mk-live on 127.0.0.1:9000. Over
plain HTTP the page could open the socket directly, but a page served
over HTTPS may only open wss:// sockets, and mk-live does not speak
TLS — so this server is the wss endpoint and forwards raw frames.

Configuration (environment):
  MKLIVE_PORT  port to listen on (default 9002)
  MKLIVE_CERT  full-chain PEM; with MKLIVE_KEY, serves HTTPS
  MKLIVE_KEY   private-key PEM

With a certificate for a public name that resolves to this machine
(kart.virtu-al.net), the Quest can open the page as a secure context
directly — no adb reverse needed.
"""
import http.client
import os
import socket
import ssl
import threading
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
        if self.path.startswith("/ws") and "websocket" in (self.headers.get("Upgrade") or "").lower():
            self._relay_ws()
            return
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

    def _relay_ws(self):
        # Forward the client's WebSocket upgrade to mk-live and pump
        # raw bytes both ways for the life of the socket.
        self.close_connection = True
        try:
            upstream = socket.create_connection((UPSTREAM_HOST, UPSTREAM_PORT), timeout=10)
        except OSError:
            self.send_error(502, "ws upstream unavailable")
            return
        lines = ["GET %s HTTP/1.1" % self.path,
                 "Host: %s:%d" % (UPSTREAM_HOST, UPSTREAM_PORT)]
        for name in ("Upgrade", "Connection", "Sec-WebSocket-Key",
                     "Sec-WebSocket-Version", "Sec-WebSocket-Protocol",
                     "Sec-WebSocket-Extensions", "Origin", "User-Agent"):
            value = self.headers.get(name)
            if value is not None:
                lines.append("%s: %s" % (name, value))
        try:
            upstream.sendall(("\r\n".join(lines) + "\r\n\r\n").encode("latin-1"))
            # Relay the handshake response head verbatim.
            head = b""
            while b"\r\n\r\n" not in head:
                chunk = upstream.recv(4096)
                if not chunk:
                    return
                head += chunk
            head, _, rest = head.partition(b"\r\n\r\n")
            self.connection.sendall(head + b"\r\n\r\n")
            if rest:
                self.connection.sendall(rest)
        except OSError:
            try:
                upstream.close()
            except OSError:
                pass
            return

        def pump(src, dst):
            try:
                while True:
                    data = src.recv(65536)
                    if not data:
                        break
                    dst.sendall(data)
            except OSError:
                pass
            finally:
                try:
                    dst.shutdown(socket.SHUT_WR)
                except OSError:
                    pass

        client = self.connection
        thread = threading.Thread(target=pump, args=(client, upstream), daemon=True)
        thread.start()
        pump(upstream, client)
        try:
            upstream.close()
        except OSError:
            pass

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
    port = int(os.environ.get("MKLIVE_PORT", "9002"))
    server = ThreadingHTTPServer(("0.0.0.0", port), Handler)
    cert = os.environ.get("MKLIVE_CERT")
    key = os.environ.get("MKLIVE_KEY")
    if cert and key:
        context = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
        context.load_cert_chain(cert, key)
        server.socket = context.wrap_socket(server.socket, server_side=True)
    server.serve_forever()
