"""A small on-disk cache for a folder's version cards."""

from __future__ import annotations

import hashlib
import json
import os
from typing import Any

CACHE_VERSION = 1


def signature(entries: list[dict[str, Any]]) -> str:
    """The names and modification times of a folder's versions."""
    payload = json.dumps(
        [[entry.get("name"), entry.get("mtime", 0)] for entry in entries], sort_keys=True
    )
    return hashlib.sha1(payload.encode("utf-8")).hexdigest()


def read(cache_dir: str, folder: str) -> dict[str, Any] | None:
    path = _path(cache_dir, folder)
    try:
        with open(path, encoding="utf-8") as handle:
            data = json.load(handle)
    except (OSError, ValueError):
        return None
    if not isinstance(data, dict) or data.get("version") != CACHE_VERSION:
        return None
    return data


def write(cache_dir: str, folder: str, stamp: str, cards: list[dict[str, Any]]) -> None:
    path = _path(cache_dir, folder)
    directory = os.path.dirname(path)
    if directory:
        os.makedirs(directory, exist_ok=True)
    temp = path + ".part"
    payload = {"version": CACHE_VERSION, "signature": stamp, "cards": cards}
    with open(temp, "w", encoding="utf-8") as handle:
        json.dump(payload, handle, ensure_ascii=False)
    os.replace(temp, path)


def _path(cache_dir: str, folder: str) -> str:
    key = hashlib.sha1(folder.lower().encode("utf-8")).hexdigest()[:16]
    return os.path.join(cache_dir, "versions", key + ".json")
