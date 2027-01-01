"""The mods folder: what is installed, and what has an update."""

from __future__ import annotations

import os
import re
from typing import Any

MOD_SUFFIXES = (".jar", ".zip", ".litemod")
DISABLED_SUFFIXES = (".disabled", ".old")


def scan(model) -> list[dict[str, Any]]:
    """Every mod file in the version's mods folder, enabled or not."""
    mods = os.path.join(model.game_path, "mods")
    entries: list[dict[str, Any]] = []
    if not os.path.isdir(mods):
        return entries
    for current, directories, files in os.walk(mods):
        directories[:] = [entry for entry in directories if not entry.startswith(".")]
        for name in files:
            path = os.path.join(current, name)
            lowered = name.lower()
            if not lowered.endswith(MOD_SUFFIXES + tuple(
                suffix + disabled for suffix in MOD_SUFFIXES for disabled in DISABLED_SUFFIXES
            )):
                continue
            enabled = lowered.endswith(MOD_SUFFIXES)
            base = name
            for suffix in DISABLED_SUFFIXES:
                if base.lower().endswith(suffix):
                    base = base[: -len(suffix)]
                    break
            entries.append(
                {
                    "name": base,
                    "file": name,
                    "path": path,
                    "enabled": enabled,
                    "size": _size(path),
                    "title": os.path.splitext(base)[0],
                    "update": None,
                }
            )
    entries.sort(key=lambda entry: entry["name"].lower())
    return entries


def set_enabled(container, model, path: str, enabled: bool) -> dict[str, Any]:
    """Enable or disable a mod by renaming it, as PCL does."""
    if not os.path.isfile(path):
        raise FileNotFoundError(path)
    folder, name = os.path.split(path)
    base = name
    for suffix in DISABLED_SUFFIXES:
        if base.lower().endswith(suffix):
            base = base[: -len(suffix)]
            break
    target = os.path.join(folder, base if enabled else base + ".disabled")
    if os.path.islink(target):
        raise OSError("Refusing symlinked mod file")
    if os.path.exists(target) and os.path.normcase(target) != os.path.normcase(path):
        raise FileExistsError(target)
    os.replace(path, target)
    return {"path": target, "enabled": enabled}


def delete(container, model, path: str, permanent: bool = False) -> None:
    """Remove a mod file, and its enabled/disabled twin."""
    folder, name = os.path.split(path)
    base = name
    for suffix in DISABLED_SUFFIXES:
        if base.lower().endswith(suffix):
            base = base[: -len(suffix)]
            break
    targets = [os.path.join(folder, candidate) for candidate in sorted({name, base, base + ".disabled", base + ".old"})]
    if any(os.path.islink(target) for target in targets):
        raise OSError("Refusing symlinked mod file")
    for target in targets:
        if not os.path.isfile(target):
            continue
        if permanent:
            os.remove(target)
            continue
        try:
            from send2trash import send2trash  # type: ignore[import-not-found]

            send2trash(target)
        except Exception as error:  # noqa: BLE001
            raise OSError("Recycle bin unavailable; choose explicit permanent removal instead") from error


def check_updates(container, model) -> str:
    """Ask CurseForge and Modrinth which mods have a newer file."""
    from mc_launcher.resources import match

    found = scan(model)
    if not found:
        return container.text("notices.noMods")
    updated = match.attach_online(container, model, found)
    return container.text("notices.modsChecked", count=updated)


def queue_update(container, model, entry: dict[str, Any]) -> str:
    """Queue the newer file of one matched mod and remove the old one when it lands."""
    online = entry.get("online") or {}
    url = online.get("url") or ""
    name = online.get("fileName") or online.get("versionNumber") or entry["file"]
    if not url or not name:
        raise ValueError("the matched project names no downloadable file")
    target = os.path.join(os.path.dirname(entry["path"]), _updated_name(entry["file"], name))
    container.downloads.enqueue(
        title=entry.get("title") or entry["name"],
        url=url,
        path=target,
        sha1=str(online.get("sha1") or ""),
        size=int(online.get("size") or -1),
    )
    return target


def _updated_name(current: str, newest: str) -> str:
    """Keep the old file's extension when the new name lacks one."""
    if os.path.splitext(newest)[1]:
        return newest
    _, extension = os.path.splitext(current)
    return newest + extension


def _size(path: str) -> int:
    try:
        return os.path.getsize(path)
    except OSError:
        return 0


def is_mod_name(name: str) -> bool:
    return bool(re.search(r"\.(jar|zip|litemod)(\.disabled|\.old)?$", name, re.IGNORECASE))


FOLDERS = {
    "mod": "mods",
    "resourcepack": "resourcepacks",
    "shader": "shaderpacks",
    "datapack": "datapacks",
}


def target_path(model, kind: str, name: str) -> str:
    """Where a downloaded resource belongs in a version, by its kind."""
    from pathlib import Path

    if not name or name in {".", ".."} or any(ch in name for ch in "/\\:"):
        raise ValueError("Invalid resource filename")
    folder = FOLDERS.get(kind, "mods")
    directory = Path(model.game_path) / folder
    target = directory / name
    if any(p.is_symlink() or getattr(p, "is_junction", lambda: False)() for p in (target, *target.parents)):
        raise ValueError("Unsafe resource path")
    directory.mkdir(parents=True, exist_ok=True)
    return str(target)
