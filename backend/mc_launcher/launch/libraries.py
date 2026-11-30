"""The classpath and the files a version needs."""

from __future__ import annotations

import os
from typing import Any

from mc_launcher.launch.arguments import rules_allow


def classpath(version, libraries_root: str) -> str:
    """Every library path for this version, in order, joined for `-cp`."""
    paths: list[str] = []
    for entry in libraries_of(version):
        relative = artifact_path(entry) or maven_path(str(entry.get("name") or ""))
        if not relative:
            continue
        path = os.path.join(libraries_root, *relative.split("/"))
        if path not in paths:
            paths.append(path)
    return os.pathsep.join(paths)


def missing_files(version, libraries_root: str, core: str) -> list[dict[str, Any]]:
    """The libraries and client jar this version still needs, with where to get them."""
    wanted: list[dict[str, Any]] = []
    for entry in libraries_of(version):
        downloads = entry.get("downloads") or {}
        artifact = downloads.get("artifact") if isinstance(downloads, dict) else None
        name = str(entry.get("name") or "")
        if isinstance(artifact, dict) and artifact.get("url"):
            relative = str(artifact.get("path") or maven_path(name))
            wanted.append(
                {
                    "path": os.path.join(libraries_root, *relative.split("/")),
                    "url": artifact.get("url"),
                    "sha1": artifact.get("sha1") or "",
                    "size": artifact.get("size") or -1,
                }
            )
            continue
        relative = maven_path(name)
        if relative:
            wanted.append(
                {
                    "path": os.path.join(libraries_root, *relative.split("/")),
                    "url": "",
                    "sha1": "",
                    "size": -1,
                }
            )
    client = (version.merged.get("downloads") or {}).get("client")
    if isinstance(client, dict) and client.get("url"):
        wanted.append(
            {
                "path": os.path.join(core, version.name + ".jar"),
                "url": client.get("url"),
                "sha1": client.get("sha1") or "",
                "size": client.get("size") or -1,
            }
        )
    return [item for item in wanted if item.get("url") and not present(item)]


def present(item: dict[str, Any]) -> bool:
    try:
        size = os.path.getsize(item["path"])
    except OSError:
        return False
    wanted = item.get("size")
    return not isinstance(wanted, int) or wanted <= 0 or size == wanted


def libraries_of(version) -> list[dict[str, Any]]:
    entries = version.merged.get("libraries")
    if not isinstance(entries, list):
        return []
    return [entry for entry in entries if isinstance(entry, dict) and rules_allow(entry.get("rules"))]


def artifact_path(entry: dict[str, Any]) -> str:
    downloads = entry.get("downloads")
    if not isinstance(downloads, dict):
        return ""
    artifact = downloads.get("artifact")
    if isinstance(artifact, dict):
        return str(artifact.get("path") or "")
    return ""


def maven_path(name: str) -> str:
    """`group:artifact:version[:classifier][@ext]` to the Maven repository path."""
    text = name.strip()
    extension = "jar"
    if "@" in text:
        text, _, extension = text.partition("@")
    parts = text.split(":")
    if len(parts) < 3:
        return ""
    group, artifact, version = parts[0], parts[1], parts[2]
    classifier = parts[3] if len(parts) > 3 else ""
    suffix = f"-{classifier}" if classifier else ""
    return "/".join(
        [*group.split("."), artifact, version, f"{artifact}-{version}{suffix}.{extension or 'jar'}"]
    )
