"""Installing a modpack into a version folder."""

from __future__ import annotations

import os
import zipfile
from typing import Any

from hanafubuki_extension import REQUEST_FAILED, RpcError

from mc_launcher.download import modpack


def inspect(container, path: str) -> dict[str, Any]:
    """Read an archive and report what installing it would do."""
    try:
        pack = modpack.read(path)
    except (OSError, zipfile.BadZipFile) as error:
        raise RpcError(REQUEST_FAILED, container.text("errors.notAModpack", error=error)) from error
    if pack.format == modpack.FORMAT_UNKNOWN:
        raise RpcError(REQUEST_FAILED, container.text("errors.unknownModpack"))
    return pack.to_json()


def install(container, path: str, target: str, *, overwrite: bool = False) -> dict[str, Any]:
    """Copy a modpack's overrides into a version folder and queue its files."""
    pack = modpack.read(path)
    if pack.format == modpack.FORMAT_UNKNOWN:
        raise RpcError(REQUEST_FAILED, container.text("errors.unknownModpack"))
    if os.path.isdir(target) and os.listdir(target) and not overwrite:
        raise RpcError(REQUEST_FAILED, container.text("errors.targetNotEmpty", path=target))
    os.makedirs(target, exist_ok=True)
    copied = 0
    with zipfile.ZipFile(path) as archive:
        for name in archive.namelist():
            if name.endswith("/"):
                continue
            relative = _strip_prefix(name)
            if relative is None:
                continue
            destination = modpack.safe_target(target, relative)
            if any(marker in name.lower() for marker in (".ds_store", "thumbs.db")):
                continue
            if _is_manifest(name):
                continue
            os.makedirs(os.path.dirname(destination) or target, exist_ok=True)
            with archive.open(name) as source, open(destination, "wb") as handle:
                handle.write(source.read())
            copied += 1
    return {
        "format": pack.format,
        "minecraft": pack.minecraft,
        "loader": pack.loader,
        "loaderVersion": pack.loader_version,
        "copied": copied,
        "files": pack.files,
        "target": target,
    }


def _strip_prefix(name: str) -> str | None:
    """Drop the archive's override container, keeping everything below it."""
    parts = name.replace("\\", "/").split("/")
    for index, part in enumerate(parts):
        if part in ("overrides", ".minecraft", "minecraft", "client-overrides"):
            return "/".join(parts[index + 1 :]) or None
    if parts[0] in ("modrinth.index.json", "manifest.json", "modpack.json", "mmc-pack.json", "mcbbs.packmeta"):
        return None
    return name


def _is_manifest(name: str) -> bool:
    lowered = name.lower()
    return any(
        lowered.endswith(manifest)
        for manifest in (
            "modrinth.index.json",
            "manifest.json",
            "modpack.json",
            "mmc-pack.json",
            "mcbbs.packmeta",
        )
    )
