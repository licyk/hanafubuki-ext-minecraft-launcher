"""Reading a modpack: PCL's six formats, and what each one installs."""

from __future__ import annotations

import json
import os
import zipfile
from dataclasses import dataclass, field
from typing import Any

FORMAT_CURSEFORGE = "curseforge"
FORMAT_MODRINTH = "modrinth"
FORMAT_HMCL = "hmcl"
FORMAT_MMC = "mmc"
FORMAT_MCBBS = "mcbbs"
FORMAT_CLIENT = "client"
FORMAT_LAUNCHER = "launcher"
FORMAT_UNKNOWN = "unknown"


@dataclass
class Modpack:
    """What a modpack archive says it holds."""

    format: str = FORMAT_UNKNOWN
    name: str = ""
    version: str = ""
    minecraft: str = ""
    loader: str = "vanilla"
    loader_version: str = ""
    files: list[dict[str, Any]] = field(default_factory=list)
    overrides: list[str] = field(default_factory=list)
    summary: str = ""
    logo: str = ""

    def to_json(self) -> dict[str, Any]:
        return {
            "format": self.format,
            "name": self.name,
            "version": self.version,
            "minecraft": self.minecraft,
            "loader": self.loader,
            "loaderVersion": self.loader_version,
            "fileCount": len(self.files),
            "overrides": self.overrides,
            "summary": self.summary,
        }


def read(path: str) -> Modpack:
    """Identify a modpack archive by the files it holds, as PCL does."""
    if not os.path.isfile(path):
        raise FileNotFoundError(path)
    with zipfile.ZipFile(path) as archive:
        names = [name for name in archive.namelist() if not name.endswith("/")]
        pack = _identify(archive, names)
    pack.overrides = sorted(
        {name.split("/", 1)[0] for name in names if "/" in name and _is_override(name)}
    )
    return pack


def _identify(archive: zipfile.ZipFile, names: list[str]) -> Modpack:
    """The archive's own manifest names its format; try the known names in turn."""
    flattened = {name.lstrip("./"): name for name in names}
    for candidate, reader in (
        ("modrinth.index.json", _read_modrinth),
        ("manifest.json", _read_curseforge_or_mcbbs),
        ("mcbbs.packmeta", _read_mcbbs),
        ("mmc-pack.json", _read_mmc),
        ("modpack.json", _read_hmcl),
    ):
        for name, actual in flattened.items():
            if name == candidate or name.endswith("/" + candidate):
                try:
                    data = json.loads(archive.read(actual).decode("utf-8-sig"))
                except (ValueError, KeyError):
                    continue
                pack = reader(data)
                if pack is not None:
                    return pack
    if any("overrides/" in "/" + name for name in names):
        return Modpack(format=FORMAT_CLIENT)
    return Modpack(format=FORMAT_UNKNOWN)


def _read_modrinth(data: dict[str, Any]) -> Modpack:
    dependencies = data.get("dependencies") or {}
    loader, loader_version = _modrinth_loader(dependencies)
    files = []
    for entry in data.get("files") or []:
        if not isinstance(entry, dict):
            continue
        downloads = entry.get("downloads") or []
        hashes = entry.get("hashes") or {}
        files.append(
            {
                "path": str(entry.get("path") or ""),
                "url": downloads[0] if downloads else "",
                "sha1": hashes.get("sha1") or "",
                "size": entry.get("fileSize") or -1,
                "required": not ((entry.get("env") or {}).get("client") == "unsupported"),
            }
        )
    return Modpack(
        format=FORMAT_MODRINTH,
        name=str(data.get("name") or ""),
        version=str(data.get("versionId") or ""),
        minecraft=str(dependencies.get("minecraft") or ""),
        loader=loader,
        loader_version=loader_version,
        files=files,
        summary=str(data.get("summary") or ""),
    )


def _modrinth_loader(dependencies: dict[str, Any]) -> tuple[str, str]:
    for key, loader in (
        ("neoforge", "neoforge"),
        ("neo-forge", "neoforge"),
        ("forge", "forge"),
        ("fabric-loader", "fabric"),
        ("quilt-loader", "quilt"),
    ):
        if key in dependencies:
            return loader, str(dependencies[key])
    return "vanilla", ""


def _read_curseforge_or_mcbbs(data: dict[str, Any]) -> Modpack | None:
    if "addons" in data:
        return _read_mcbbs(data)
    if "minecraft" not in data:
        return None
    minecraft = data.get("minecraft") or {}
    loader, loader_version = _curseforge_loader(minecraft.get("modLoaders") or [])
    files = [
        {
            "projectId": entry.get("projectID"),
            "fileId": entry.get("fileID"),
            "required": bool(entry.get("required")),
        }
        for entry in data.get("files") or []
        if isinstance(entry, dict)
    ]
    return Modpack(
        format=FORMAT_CURSEFORGE,
        name=str(data.get("name") or ""),
        version=str(data.get("version") or ""),
        minecraft=str(minecraft.get("version") or ""),
        loader=loader,
        loader_version=loader_version,
        files=files,
        summary=str(data.get("author") or ""),
    )


def _curseforge_loader(entries: list[Any]) -> tuple[str, str]:
    best = ("vanilla", "")
    for entry in entries:
        if not isinstance(entry, dict):
            continue
        identity = str(entry.get("id") or "")
        if not entry.get("primary") and best[0] != "vanilla":
            continue
        for prefix, loader in (
            ("neoforge-", "neoforge"),
            ("forge-", "forge"),
            ("fabric-", "fabric"),
            ("quilt-", "quilt"),
        ):
            if identity.startswith(prefix):
                best = (loader, identity[len(prefix):])
    return best


def _read_mcbbs(data: dict[str, Any]) -> Modpack:
    addons = data.get("addons") or {}
    minecraft = str(addons.get("game") or "")
    loader, loader_version = "vanilla", ""
    for key, name in (("neoforged", "neoforge"), ("forge", "forge"), ("fabric", "fabric")):
        if key in addons:
            loader, loader_version = name, str(addons[key])
    return Modpack(
        format=FORMAT_MCBBS,
        name=str((data.get("launchInfo") or {}).get("title") or ""),
        minecraft=minecraft,
        loader=loader,
        loader_version=loader_version,
    )


def _read_mmc(data: dict[str, Any]) -> Modpack:
    minecraft, loader, loader_version = "", "vanilla", ""
    for component in data.get("components") or []:
        if not isinstance(component, dict):
            continue
        uid = str(component.get("uid") or "")
        version = str(component.get("version") or "")
        if uid == "net.minecraft":
            minecraft = version
        elif uid == "net.minecraftforge":
            loader, loader_version = "forge", version
        elif uid in ("net.neoforged", "net.neoforged.neoform"):
            loader, loader_version = "neoforge", version
        elif uid == "org.quiltmc.quilt-loader":
            loader, loader_version = "quilt", version
        elif uid == "net.fabricmc.fabric-loader":
            loader, loader_version = "fabric", version
    return Modpack(
        format=FORMAT_MMC,
        name=str(data.get("name") or ""),
        minecraft=minecraft,
        loader=loader,
        loader_version=loader_version,
    )


def _read_hmcl(data: dict[str, Any]) -> Modpack:
    return Modpack(
        format=FORMAT_HMCL,
        name=str(data.get("name") or ""),
        minecraft=str(data.get("gameVersion") or ""),
    )


def _is_override(name: str) -> bool:
    head = name.split("/", 1)[0]
    return head in ("overrides", ".minecraft", "minecraft", "client-overrides", "server-overrides")


def safe_target(root: str, relative: str) -> str:
    """Confine an entry's path to the destination, refusing an escape."""
    cleaned = relative.replace("\\", "/").lstrip("/")
    target = os.path.normpath(os.path.join(root, cleaned))
    root_norm = os.path.normpath(root)
    if os.path.commonpath([root_norm, target]) != root_norm:
        raise ValueError(f"{relative} would leave the instance")
    from pathlib import Path
    path = Path(target).absolute()
    if any(p.is_symlink() or getattr(p, "is_junction", lambda: False)() for p in (path, *path.parents)):
        raise ValueError("Unsafe modpack target path")
    return target
