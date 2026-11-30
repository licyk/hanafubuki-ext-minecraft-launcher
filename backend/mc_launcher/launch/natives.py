"""Unpacking a version's native libraries into its natives folder."""

from __future__ import annotations

import os
import zipfile
from typing import Any

from mc_launcher.launch.arguments import rules_allow


def extract(version, libraries_root: str, natives_dir: str) -> int:
    """Copy every native file whose rules apply, as PCL does before a launch."""
    os.makedirs(natives_dir, exist_ok=True)
    copied = 0
    for entry in _native_libraries(version):
        downloads = entry.get("downloads") or {}
        classifiers = downloads.get("classifiers") if isinstance(downloads, dict) else None
        if not isinstance(classifiers, dict):
            continue
        for classifier, artifact in classifiers.items():
            if not _classifier_applies(str(classifier), entry):
                continue
            if not isinstance(artifact, dict) or not artifact.get("path"):
                continue
            path = os.path.join(libraries_root, *str(artifact["path"]).split("/"))
            copied += _extract_jar(path, natives_dir)
    return copied


def missing_natives(version, libraries_root: str) -> list[dict[str, Any]]:
    """The native archives a launch still needs."""
    wanted: list[dict[str, Any]] = []
    for entry in _native_libraries(version):
        downloads = entry.get("downloads") or {}
        classifiers = downloads.get("classifiers") if isinstance(downloads, dict) else None
        if not isinstance(classifiers, dict):
            continue
        for classifier, artifact in classifiers.items():
            if not _classifier_applies(str(classifier), entry):
                continue
            if not isinstance(artifact, dict) or not artifact.get("url"):
                continue
            path = os.path.join(libraries_root, *str(artifact["path"]).split("/"))
            if not os.path.isfile(path):
                wanted.append(
                    {
                        "path": path,
                        "url": artifact["url"],
                        "sha1": artifact.get("sha1") or "",
                        "size": artifact.get("size") or -1,
                    }
                )
    return wanted


def _native_libraries(version) -> list[dict[str, Any]]:
    entries = version.merged.get("libraries")
    if not isinstance(entries, list):
        return []
    return [
        entry
        for entry in entries
        if isinstance(entry, dict)
        and rules_allow(entry.get("rules"))
        and (entry.get("natives") or (entry.get("downloads") or {}).get("classifiers"))
    ]


def _classifier_applies(classifier: str, entry: dict[str, Any]) -> bool:
    """A classifier names the operating system, sometimes the architecture."""
    lowered = classifier.lower()
    if "windows" not in lowered and "natives-windows" not in lowered:
        if "osx" not in lowered and "linux" not in lowered:
            return True
        return False
    if "arm64" in lowered or "aarch64" in lowered:
        return False
    return True


def _extract_jar(path: str, target: str) -> int:
    if not os.path.isfile(path):
        return 0
    copied = 0
    try:
        with zipfile.ZipFile(path) as archive:
            for name in archive.namelist():
                if name.endswith("/") or "/" in name.strip("/"):
                    continue
                if name.lower().endswith((".dll", ".so", ".dylib", ".jnilib")):
                    destination = os.path.join(target, os.path.basename(name))
                    with archive.open(name) as source, open(destination, "wb") as handle:
                        handle.write(source.read())
                    copied += 1
    except (OSError, zipfile.BadZipFile):
        return copied
    return copied
