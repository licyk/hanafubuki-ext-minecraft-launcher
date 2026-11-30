"""The dependencies a backend module shares.

One container is built when the backend activates, so every module reaches the
same settings store, HTTP client and task registry without importing each other.
"""

from __future__ import annotations

import threading
from dataclasses import dataclass, field
from typing import Any


@dataclass
class Container:
    host: Any = None
    data_dir: str = ""
    locale: str = "en"
    platform: str = "windows"
    instances_dir: str = ""
    strings: dict[str, dict[str, str]] = field(default_factory=dict)
    lock: threading.RLock = field(default_factory=threading.RLock)
    settings: Any = None
    tasks: Any = None
    events: Any = None
    http: Any = None
    downloader: Any = None
    accounts: Any = None
    folders: Any = None
    launch: Any = None
    downloads: Any = None
    resources: Any = None
    mods: Any = None

    def text(self, key: str, **values: Any) -> str:
        """Resolve one of the backend's own strings in the host's language."""
        table = self.strings.get(self.locale) or self.strings.get("en") or {}
        text = _lookup(table, key) or _lookup(self.strings.get("en") or {}, key) or key
        for name, value in values.items():
            text = text.replace("{" + name + "}", str(value))
        return text


def _lookup(table: dict[str, Any], key: str) -> str:
    """A dotted key reads nested objects, as the locales are laid out."""
    current: Any = table
    for part in key.split("."):
        if not isinstance(current, dict):
            return ""
        current = current.get(part)
    return current if isinstance(current, str) else ""
