"""Shared pytest fixtures — local mock HTTP server for crawl tests."""
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer

import pytest


class _SlowSiteHandler(BaseHTTPRequestHandler):
    """Serves a home page with 20 links; each /page/N takes 0.4s."""

    def do_GET(self):
        import time

        if self.path == "/robots.txt":
            self._respond(200, b"User-agent: *\nAllow: /\n")
        elif self.path in ("/", ""):
            links = "".join(f'<a href="/page/{i}">Page {i}</a>' for i in range(20))
            body = f"<html><body><h1>Home</h1>{links}</body></html>".encode()
            self._respond(200, body)
        elif self.path.startswith("/page/"):
            time.sleep(0.4)
            body = b"<html><body><h1>Slow Page</h1><a href='/'>Home</a></body></html>"
            self._respond(200, body)
        else:
            self._respond(404, b"Not Found")

    def _respond(self, code: int, body: bytes) -> None:
        self.send_response(code)
        self.send_header("Content-Type", "text/html")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, *_args) -> None:
        pass  # suppress server logs during tests


@pytest.fixture(scope="session")
def slow_site_url() -> str:
    server = HTTPServer(("127.0.0.1", 0), _SlowSiteHandler)
    port = server.server_address[1]
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    yield f"http://127.0.0.1:{port}"
    server.shutdown()
