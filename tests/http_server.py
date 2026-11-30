"""A local HTTP server for the downloader tests: ranges, failures and slow chunks."""

from __future__ import annotations

import threading
from dataclasses import dataclass, field
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer


@dataclass
class Route:
    """One served path's body, and how it misbehaves."""

    body: bytes
    status: int = 200
    support_range: bool = True
    chunk: int = 0
    delay: float = 0.0
    hits: int = 0
    lock: threading.Lock = field(default_factory=threading.Lock)


class _Handler(BaseHTTPRequestHandler):
    routes: dict[str, Route] = {}

    def log_message(self, format: str, *args) -> None:  # noqa: A002 - the base signature
        return

    def do_HEAD(self) -> None:  # noqa: N802 - the base name
        route = self.routes.get(self.path)
        if route is None or route.status != 200:
            self.send_error(404)
            return
        self.send_response(200)
        self.send_header("Content-Length", str(len(route.body)))
        self.send_header("Accept-Ranges", "bytes" if route.support_range else "none")
        self.end_headers()

    def do_GET(self) -> None:  # noqa: N802 - the base name
        route = self.routes.get(self.path)
        if route is None:
            self.send_error(404)
            return
        with route.lock:
            route.hits += 1
        if route.status != 200:
            self.send_error(route.status)
            return
        body = route.body
        start = 0
        end = len(body)
        header = self.headers.get("Range")
        if header and route.support_range:
            piece = header.split("=", 1)[1]
            low, _, high = piece.partition("-")
            start = int(low) if low else 0
            end = int(high) + 1 if high else len(body)
        payload = body[start:end]
        self.send_response(206 if header and route.support_range else 200)
        self.send_header("Content-Length", str(len(payload)))
        self.send_header("Accept-Ranges", "bytes" if route.support_range else "none")
        self.end_headers()
        step = route.chunk or len(payload) or 1
        for offset in range(0, len(payload), step):
            self.wfile.write(payload[offset : offset + step])
            if route.delay:
                import time

                time.sleep(route.delay)


class LocalServer:
    """Serves routes on loopback until it is closed."""

    def __init__(self) -> None:
        self.routes: dict[str, Route] = {}
        handler = type("Handler", (_Handler,), {"routes": self.routes})
        self._server = ThreadingHTTPServer(("127.0.0.1", 0), handler)
        self._thread = threading.Thread(target=self._server.serve_forever, daemon=True)
        self._thread.start()

    @property
    def base(self) -> str:
        host, port = self._server.server_address[:2]
        return f"http://{host}:{port}"

    def serve(self, path: str, body: bytes, **options) -> str:
        self.routes[path] = Route(body=body, **options)
        return self.base + path

    def route(self, path: str) -> Route:
        return self.routes[path]

    def close(self) -> None:
        self._server.shutdown()
        self._server.server_close()
