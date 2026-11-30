"""Completing a version's files: PCL's `DlClientFix`, on the launcher's own queue."""

from __future__ import annotations

from typing import Any


def fix_files(container, model) -> str:
    """Queue the missing client jar, libraries and assets."""
    from mc_launcher.launch import assets, libraries
    from mc_launcher.net.sources import asset_urls, mirror_for, rewrite

    if container.settings.instance_bool(model.instance_id, "VersionAdvanceAssetsV2"):
        return container.text("notices.fixSkipped")
    version = model.version_json
    root = model.game_path
    mirror = mirror_for(container)
    queued = 0
    from mc_launcher.launch import natives

    for item in natives.missing_natives(version, _join(root, "libraries")):
        container.downloads.enqueue(
            title="natives/" + str(item["path"]).split("/")[-1],
            url=rewrite(str(item["url"]), mirror),
            path=str(item["path"]),
            sha1=str(item.get("sha1") or ""),
            size=int(item.get("size") or -1),
        )
        queued += 1
    for item in libraries.missing_files(version, _join(root, "libraries"), model.core):
        url = rewrite(str(item["url"]), mirror)
        container.downloads.enqueue(
            title=version.name + "/" + str(item["path"]).split("/")[-1],
            url=url,
            path=str(item["path"]),
            sha1=str(item.get("sha1") or ""),
            size=int(item.get("size") or -1),
        )
        queued += 1
    index = (version.merged.get("assetIndex") or {})
    if isinstance(index, dict) and index.get("id"):
        for item in assets.missing_objects(_join(root, "assets"), str(index["id"])):
            candidates = asset_urls(str(item["sha1"]))
            url = candidates[1] if mirror else candidates[0]
            container.downloads.enqueue(
                title="assets/" + str(item["sha1"])[:8],
                url=url,
                path=str(item["path"]),
                sha1=str(item.get("sha1") or ""),
                size=int(item.get("size") or -1),
            )
            queued += 1
    return container.text("notices.fixQueued", count=queued)


def _join(root: str, name: str) -> str:
    import os

    return os.path.join(root, name)
