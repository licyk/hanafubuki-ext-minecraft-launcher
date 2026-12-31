"""A small HTTP client: no third-party module, no proxy surprises."""

from __future__ import annotations

import gzip
import json
import os
import threading
import urllib.error
import urllib.request
from urllib.parse import urlsplit
from typing import Any

USER_AGENT = "Hanafubuki-MinecraftLauncher/0.1 (+https://github.com/licyk/hanafubuki-ext-minecraft-launcher)"
DEFAULT_TIMEOUT = 25.0


class SafeRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        redirected = super().redirect_request(req, fp, code, msg, headers, newurl)
        if redirected and urlsplit(req.full_url).netloc != urlsplit(newurl).netloc:
            for header in ("Authorization", "X-api-key", "Cookie"):
                redirected.remove_header(header)
        return redirected


class HttpClient:
    """Reads text and JSON, and knows the hosts that want a browser-like UA."""

    def __init__(self, container) -> None:
        self.container = container
        self._lock = threading.Lock()
        self._proxy: str | None = None

    def set_proxy(self, proxy: str | None) -> None:
        with self._lock:
            self._proxy = proxy or None

    def api_key(self) -> str:
        return self.container.settings.get_str("CurseForgeKey") if self.container.settings else ""

    def open(
        self,
        url: str,
        *,
        timeout: float = DEFAULT_TIMEOUT,
        headers: dict[str, str] | None = None,
        body: str | None = None,
        method: str | None = None,
    ):
        extra = dict(headers or {})
        if body is not None:
            extra.setdefault("Content-Type", "application/json")
        request = urllib.request.Request(
            url,
            data=None if body is None else body.encode("utf-8"),
            headers=self._headers(url, extra),
            method=method or ("GET" if body is None else "POST"),
        )
        with self._lock:
            proxy = self._proxy
        policy = urllib.request.ProxyHandler({"http": proxy, "https": proxy}) if proxy else urllib.request.ProxyHandler()
        opener = urllib.request.build_opener(policy, SafeRedirect())
        return opener.open(request, timeout=timeout)

    def fetch_text(
        self,
        url: str,
        *,
        timeout: float = DEFAULT_TIMEOUT,
        body: str | None = None,
        method: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> str:
        with self.open(url, timeout=timeout, body=body, method=method, headers=headers) as response:
            payload = response.read()
            if response.headers.get("Content-Encoding") == "gzip":
                payload = gzip.decompress(payload)
        return payload.decode("utf-8", errors="replace")

    def fetch_json(
        self,
        url: str,
        *,
        timeout: float = DEFAULT_TIMEOUT,
        body: str | None = None,
        method: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        return json.loads(self.fetch_text(url, timeout=timeout, body=body, method=method, headers=headers))

    def _headers(self, url: str, extra: dict[str, str] | None) -> dict[str, str]:
        headers = {"User-Agent": USER_AGENT, "Accept-Encoding": "gzip"}
        key = self.api_key()
        if key and urlsplit(url).scheme == "https" and urlsplit(url).hostname == "api.curseforge.com":
            headers["x-api-key"] = key
        if extra:
            headers.update(extra)
        return headers

    def save(self, url: str, path: str, *, expected_sha1: str = "", timeout: float = 60.0) -> dict[str, Any]:
        """Download a file to `path`, checking its SHA-1 when one is given."""
        from mc_launcher.net.hash import sha1_file

        directory = os.path.dirname(path)
        if directory:
            os.makedirs(directory, exist_ok=True)
        temp = path + ".part"
        try:
            with self.open(url, timeout=timeout) as response, open(temp, "wb") as handle:
                while True:
                    chunk = response.read(65536)
                    if not chunk:
                        break
                    handle.write(chunk)
            if expected_sha1 and sha1_file(temp).lower() != expected_sha1.lower():
                os.remove(temp)
                raise ValueError(f"{os.path.basename(path)} failed its SHA-1 check")
            os.replace(temp, path)
        finally:
            if os.path.exists(temp):
                try:
                    os.remove(temp)
                except OSError:
                    pass
        return {"path": path, "sha1": sha1_file(path)}


def is_bad_network(error: BaseException) -> bool:
    return isinstance(error, (urllib.error.URLError, TimeoutError, OSError))
