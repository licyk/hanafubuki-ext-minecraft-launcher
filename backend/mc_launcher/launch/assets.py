"""The asset index a version names, and the objects under it."""

from __future__ import annotations

import json
import os
from typing import Any

from hanafubuki_extension import REQUEST_FAILED, RpcError


def ensure_asset_index(container, version, assets_root: str) -> str:
    """The index name, downloaded to `assets/indexes/<id>.json` when absent."""
    index = version.merged.get("assetIndex") or {}
    if not isinstance(index, dict):
        return "legacy"
    name = str(index.get("id") or "legacy")
    path = os.path.join(assets_root, "indexes", name + ".json")
    if os.path.isfile(path):
        return name
    url = index.get("url")
    if not isinstance(url, str) or not url.startswith("http"):
        return name
    try:
        body = container.http.fetch_text(url)
    except Exception as error:  # noqa: BLE001 - a missing index fails the launch here
        raise RpcError(REQUEST_FAILED, container.text("errors.assetIndex", error=error)) from error
    write_atomically(path, body)
    return name


def missing_objects(assets_root: str, index_name: str) -> list[dict[str, Any]]:
    """The asset objects that are still missing, with their URL and hash."""
    path = os.path.join(assets_root, "indexes", index_name + ".json")
    try:
        with open(path, encoding="utf-8") as handle:
            index = json.load(handle)
    except (OSError, ValueError):
        return []
    objects = index.get("objects") if isinstance(index, dict) else None
    if not isinstance(objects, dict):
        return []
    missing: list[dict[str, Any]] = []
    for entry in objects.values():
        if not isinstance(entry, dict):
            continue
        hash_value = str(entry.get("hash") or "")
        if len(hash_value) < 3:
            continue
        target = os.path.join(assets_root, "objects", hash_value[:2], hash_value)
        if os.path.isfile(target):
            continue
        missing.append(
            {
                "path": target,
                "url": f"https://resources.download.minecraft.net/{hash_value[:2]}/{hash_value}",
                "sha1": hash_value,
                "size": entry.get("size") or -1,
            }
        )
    return missing


def write_atomically(path: str, text: str) -> None:
    directory = os.path.dirname(path)
    if directory:
        os.makedirs(directory, exist_ok=True)
    temp = path + ".part"
    with open(temp, "w", encoding="utf-8") as handle:
        handle.write(text)
    os.replace(temp, path)
