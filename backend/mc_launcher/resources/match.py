"""Matching local mod files against CurseForge and Modrinth."""

from __future__ import annotations

import json
from typing import Any

from mc_launcher.resources.fingerprint import curseforge_fingerprint, modrinth_hash

CURSEFORGE_FINGERPRINTS = "https://api.curseforge.com/v1/fingerprints/432"
CURSEFORGE_MODS = "https://api.curseforge.com/v1/mods"
MODRINTH_VERSION_FILES = "https://api.modrinth.com/v2/version_files"
MODRINTH_PROJECTS = "https://api.modrinth.com/v2/projects"


def attach_online(container, model, entries: list[dict[str, Any]]) -> int:
    """Fill in each mod's project, and whether a newer file exists."""
    enabled = [entry for entry in entries if entry.get("enabled")]
    if not enabled:
        return 0
    matched = _attach_modrinth(container, enabled)
    if container.settings.get_str("CurseForgeKey"):
        matched += _attach_curseforge(container, enabled)
    return matched


def _attach_modrinth(container, entries: list[dict[str, Any]]) -> int:
    hashes: dict[str, dict[str, Any]] = {}
    for entry in entries:
        try:
            digest = modrinth_hash(entry["path"])
        except OSError:
            continue
        hashes[digest] = entry
        entry["modrinthHash"] = digest
    if not hashes:
        return 0
    try:
        answer = container.http.fetch_json(
            MODRINTH_VERSION_FILES,
            body=json.dumps({"hashes": list(hashes), "algorithm": "sha1"}),
            method="POST",
        )
    except Exception:  # noqa: BLE001 - a lookup failure leaves the list as it is
        return 0
    if not isinstance(answer, dict):
        return 0
    projects: list[str] = []
    for digest, version in answer.items():
        entry = hashes.get(digest)
        if entry is None or not isinstance(version, dict):
            continue
        project_id = str(version.get("project_id") or "")
        files = version.get("files") or []
        primary = next(
            (entry for entry in files if isinstance(entry, dict) and entry.get("primary")),
            files[0] if files else {},
        )
        hashes = (primary.get("hashes") or {}) if isinstance(primary, dict) else {}
        entry["online"] = {
            "platform": "modrinth",
            "projectId": project_id,
            "versionId": version.get("id") or "",
            "name": version.get("name") or "",
            "versionNumber": version.get("version_number") or "",
            "url": str(primary.get("url") or "") if isinstance(primary, dict) else "",
            "fileName": str(primary.get("filename") or "") if isinstance(primary, dict) else "",
            "sha1": str(hashes.get("sha1") or "") if isinstance(hashes, dict) else "",
            "size": int(primary.get("size") or -1) if isinstance(primary, dict) else -1,
        }
        if project_id and project_id not in projects:
            projects.append(project_id)
    if projects:
        _apply_project_names(container, entries, projects)
    return sum(1 for entry in entries if entry.get("online"))


def _apply_project_names(container, entries, projects: list[str]) -> None:
    url = MODRINTH_PROJECTS + "?ids=" + json.dumps(projects)
    try:
        answer = container.http.fetch_json(url)
    except Exception:  # noqa: BLE001 - the names are only a nicety
        return
    if not isinstance(answer, list):
        return
    names = {
        str(project.get("id")): {
            "title": project.get("title") or "",
            "slug": project.get("slug") or "",
            "description": project.get("description") or "",
        }
        for project in answer
        if isinstance(project, dict)
    }
    for entry in entries:
        online = entry.get("online")
        if not online or online.get("platform") != "modrinth":
            continue
        info = names.get(str(online.get("projectId")))
        if info:
            entry["title"] = info["title"] or entry["title"]
            entry["description"] = info["description"]


def _attach_curseforge(container, entries: list[dict[str, Any]]) -> int:
    fingerprints: dict[int, dict[str, Any]] = {}
    for entry in entries:
        if entry.get("online"):
            continue
        try:
            fingerprints[curseforge_fingerprint(entry["path"])] = entry
        except OSError:
            continue
    if not fingerprints:
        return 0
    try:
        answer = container.http.fetch_json(
            CURSEFORGE_FINGERPRINTS,
            body=json.dumps({"fingerprints": list(fingerprints)}),
            method="POST",
        )
    except Exception:  # noqa: BLE001 - a lookup failure leaves the list as it is
        return 0
    data = answer.get("data") if isinstance(answer, dict) else None
    exact = data.get("exactMatches") if isinstance(data, dict) else None
    if not isinstance(exact, list):
        return 0
    count = 0
    for match in exact:
        if not isinstance(match, dict):
            continue
        entry = fingerprints.get(match.get("id"))
        if entry is None:
            continue
        file_info = match.get("file") or {}
        hashes = {
            item.get("algo"): item.get("value")
            for item in file_info.get("hashes") or []
            if isinstance(item, dict)
        }
        entry["online"] = {
            "platform": "curseforge",
            "projectId": str(file_info.get("modId") or ""),
            "versionId": str(file_info.get("id") or ""),
            "name": file_info.get("displayName") or "",
            "versionNumber": file_info.get("fileName") or "",
            "url": str(file_info.get("downloadUrl") or ""),
            "fileName": str(file_info.get("fileName") or ""),
            "sha1": str(hashes.get(1) or hashes.get("1") or ""),
            "size": int(file_info.get("fileLength") or -1),
        }
        count += 1
    return count
