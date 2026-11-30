"""Exporting a version as a Modrinth modpack, the way PCL writes one."""

from __future__ import annotations

import json
import os
import zipfile
from typing import Any

from hanafubuki_extension import REQUEST_FAILED, RpcError

from mc_launcher.resources import rules

DEFAULT_RULES = (
    "options.txt|configureddefaults/|mods/|!mods/*.disabled|!mods/*.old|coremods/|lib/|"
    "config/|defaultconfigs/|scripts/|resourcepacks/|shaderpacks/|LICEN*"
)

SKIPPED_AT_ROOT = ("assets", "versions", "libraries")
SKIPPED_ANYWHERE = (
    "structureCacheV1",
    ".fabric",
    ".git",
    "avatar-cache",
    "cosmetic-cache",
)
SKIPPED_FILES = ("*.log", "*.dat_old", "*.BakaCoreInfo", "hmclversion.cfg", "log4j2.xml")


def export_modpack(container, model, path: str = "", *, include_assets: bool = False) -> str:
    """Write a `.mrpack` for a version, with its identity as PCL writes it."""
    target = path or os.path.join(model.core, model.name + ".mrpack")
    detail = model.summary()
    index = {
        "game": "minecraft",
        "formatVersion": 1,
        "versionId": detail.get("version") or model.name,
        "name": detail.get("name") or model.name,
        "summary": detail.get("customInfo") or "",
        "files": [],
        "dependencies": _dependencies(container, model, detail),
    }
    compiled = rules.parse(DEFAULT_RULES)
    directory = os.path.dirname(target)
    if directory:
        os.makedirs(directory, exist_ok=True)
    with zipfile.ZipFile(target, "w", zipfile.ZIP_DEFLATED) as archive:
        for relative, absolute in _walk(model.game_path):
            if not rules.allowed(relative, compiled):
                continue
            if any(relative.endswith(pattern.lstrip("*")) for pattern in SKIPPED_FILES):
                continue
            if not include_assets and _is_hashed_asset(relative):
                continue
            archive.write(absolute, "overrides/" + relative)
        archive.writestr("modrinth.index.json", json.dumps(index, ensure_ascii=False, indent=2))
    return target


def read_export(path: str) -> dict[str, Any]:
    """The index of an exported archive, for the page to show."""
    try:
        with zipfile.ZipFile(path) as archive:
            return json.loads(archive.read("modrinth.index.json").decode("utf-8-sig"))
    except (OSError, KeyError, ValueError, zipfile.BadZipFile) as error:
        raise RpcError(REQUEST_FAILED, str(error)) from error


def _dependencies(container, model, detail: dict[str, Any]) -> dict[str, str]:
    dependencies = {"minecraft": str(detail.get("version") or "")}
    for key, value in (detail.get("loaders") or {}).items():
        map_key = {
            "forge": "forge",
            "neoforge": "neoforge",
            "fabric": "fabric-loader",
            "quilt": "quilt-loader",
        }.get(key)
        if map_key and value:
            dependencies[map_key] = str(value)
    return dependencies


def _walk(root: str):
    root = os.path.abspath(root)
    for current, directories, files in os.walk(root):
        relative_dir = os.path.relpath(current, root).replace("\\", "/")
        directories[:] = [
            entry
            for entry in directories
            if entry not in SKIPPED_ANYWHERE
            and not (relative_dir == "." and entry in SKIPPED_AT_ROOT)
        ]
        for name in files:
            absolute = os.path.join(current, name)
            relative = os.path.relpath(absolute, root).replace("\\", "/")
            yield relative, absolute


def _is_hashed_asset(relative: str) -> bool:
    parts = relative.split("/")
    return len(parts) == 3 and parts[0] == "assets" and parts[1] == "objects"
