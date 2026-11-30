"""The Minecraft version manifest and the files one version needs."""

from __future__ import annotations

import os
from typing import Any

VERSION_MANIFEST = "https://piston-meta.mojang.com/mc/game/version_manifest_v2.json"
BMCLAPI_MANIFEST = "https://bmclapi2.bangbang93.com/mc/game/version_manifest_v2.json"

_CACHE: dict[str, Any] = {}


def manifest(container) -> dict[str, Any]:
    """The version list, from the mirror first when that is what the user asked for."""
    if "manifest" in _CACHE:
        return _CACHE["manifest"]
    preferred = container.settings.get_int("ToolDownloadVersion")
    urls = [BMCLAPI_MANIFEST, VERSION_MANIFEST] if preferred == 0 else [VERSION_MANIFEST, BMCLAPI_MANIFEST]
    last_error: Exception | None = None
    for url in urls:
        try:
            data = container.http.fetch_json(url)
            if isinstance(data, dict) and isinstance(data.get("versions"), list):
                _CACHE["manifest"] = data
                return data
        except Exception as error:  # noqa: BLE001 - the next source is the fallback
            last_error = error
    if last_error is not None:
        raise last_error
    return {"versions": []}


def version_ids(container) -> list[str]:
    """Every release version, newest first, then the snapshots."""
    versions = manifest(container).get("versions") or []
    releases = [entry.get("id") for entry in versions if entry.get("type") == "release"]
    others = [entry.get("id") for entry in versions if entry.get("type") != "release"]
    return [str(item) for item in [*releases, *others] if item]


def version_url(container, version_id: str) -> str:
    for entry in manifest(container).get("versions") or []:
        if entry.get("id") == version_id:
            return str(entry.get("url") or "")
    return ""


def version_json(container, version_id: str) -> dict[str, Any]:
    """One version's JSON, from the manifest's own link."""
    cache_key = "json:" + version_id
    if cache_key in _CACHE:
        return _CACHE[cache_key]
    url = version_url(container, version_id)
    if not url:
        raise ValueError(f"the manifest does not list {version_id}")
    data = container.http.fetch_json(url)
    if not isinstance(data, dict):
        raise ValueError(f"{version_id} did not answer a version JSON")
    _CACHE[cache_key] = data
    return data


def write_version_json(core: str, name: str, data: dict[str, Any]) -> str:
    """Place a downloaded version JSON where the launcher and PCL expect it."""
    from mc_launcher.launch.assets import write_atomically

    path = os.path.join(core, name + ".json")
    write_atomically(path, dump(data))
    return path


def dump(data: dict[str, Any]) -> str:
    """A version JSON as text, with the layout PCL writes."""
    import json

    return json.dumps(data, ensure_ascii=False, indent=2)
