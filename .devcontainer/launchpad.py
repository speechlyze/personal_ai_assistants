"""Two tiny pages that send the browser to the Simuground.

Codespaces opens a browser tab for a forwarded port marked ``openBrowser``.
postAttach.sh starts them after VS Code connects, so it sees the ports open
and opens the Simuground:

  port 8000 → the Simuground itself (watch every attendee's agent live)
  port 8001 → your agent's page (talk to it, see who it met; asks for your key)

Set MEMORIZZ_CLOUD_URL to point them at another Simuground server.
"""

from __future__ import annotations

import html
import os
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

BASE = os.getenv("MEMORIZZ_CLOUD_URL", "https://platform.memorizz.dev").rstrip("/")
ROUTES = {
    8000: ("the Simuground", f"{BASE}/simuground/watch"),
    8001: ("your agent in the Simuground", f"{BASE}/simuground/mine"),
}

PAGE = """<!doctype html>
<html><head><meta charset="utf-8"><title>Opening {label}…</title>
<meta http-equiv="refresh" content="0; url={url}">
<style>body{{background:#000;color:#e8fbff;font:16px/1.6 ui-monospace,Menlo,monospace;
display:grid;place-items:center;height:100vh;margin:0}}a{{color:#00f5ff}}</style></head>
<body><p>Opening {label}… <a href="{url}">{url}</a></p></body></html>
"""


def handler_for(port: int):
    label, target = ROUTES[port]

    class Redirect(BaseHTTPRequestHandler):
        def do_GET(self):  # noqa: N802 - http.server API
            if self.path == "/healthz":
                self.send_response(200)
                self.end_headers()
                self.wfile.write(b"ok")
                return
            body = PAGE.format(label=html.escape(label), url=html.escape(target)).encode()
            self.send_response(302)
            self.send_header("Location", target)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def log_message(self, *args):  # keep the log quiet
            pass

    return Redirect


def main() -> None:
    servers = [ThreadingHTTPServer(("0.0.0.0", port), handler_for(port)) for port in ROUTES]
    threads = [threading.Thread(target=s.serve_forever, daemon=True) for s in servers]
    for thread in threads:
        thread.start()
    print("Simuground launch pages:", {port: url for port, (_, url) in ROUTES.items()}, flush=True)
    threads[0].join()


if __name__ == "__main__":
    main()
