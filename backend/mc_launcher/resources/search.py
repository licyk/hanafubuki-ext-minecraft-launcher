"""Searching CurseForge and Modrinth at once."""

from __future__ import annotations

import json
import threading
import urllib.parse
from typing import Any

from hanafubuki_extension import REQUEST_FAILED, RpcError

from mc_launcher.resources import project

PAGE_SIZE = 20
PLATFORM_WEIGHT = {
    "mod": {"curseforge": 1, "modrinth": 5},
    "modpack": {"curseforge": 1, "modrinth": 5},
    "datapack": {"curseforge": 10, "modrinth": 1},
    "resourcepack": {"curseforge": 1, "modrinth": 4},
    "shader": {"curseforge": 1, "modrinth": 4},
}


def search(
    container,
    *,
    kind: str = "mod",
    query: str = "",
    game_version: str = "",
    loader: str = "",
    platforms: list[str] | None = None,
    page: int = 0,
) -> dict[str, Any]:
    """Search both platforms, merge, remove duplicates and sort."""
    wanted = [name for name in (platforms or ["curseforge", "modrinth"]) if name]
    results: list[project.Project] = []
    errors: list[str] = []
    lock = threading.Lock()

    def run(name: str) -> None:
        try:
            if name == "curseforge":
                found = _curseforge(container, kind, query, game_version, loader, page)
            else:
                found = _modrinth(container, kind, query, game_version, loader, page)
        except Exception as error:  # noqa: BLE001 - one platform may be down
            with lock:
                errors.append(f"{name}: {error}")
            return
        with lock:
            results.extend(found)

    threads = [threading.Thread(target=run, args=(name,), daemon=True) for name in wanted]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join(timeout=30)
    unique = _dedupe(results)
    unique.sort(key=lambda entry: _score(entry, kind, bool(query)), reverse=True)
    return {
        "results": [entry.to_json() for entry in unique],
        "errors": errors,
        "page": page,
        "hasMore": len(unique) >= PAGE_SIZE,
    }


def detail(container, platform: str, project_id: str, *, with_files: bool = True) -> dict[str, Any]:
    """One project, with the files a download would pick from."""
    if platform == "curseforge":
        if not container.settings.get_str("CurseForgeKey"):
            raise RpcError(REQUEST_FAILED, container.text("errors.curseforgeKey"))
        data = container.http.fetch_json(project.CURSEFORGE_MOD + "/" + project_id)
        entry = project.from_curseforge((data or {}).get("data") or {})
        if with_files:
            files = container.http.fetch_json(
                project.CURSEFORGE_FILES.format(id=project_id) + "?pageSize=50"
            )
            entry.files = [
                project.file_from_curseforge(item)
                for item in (files or {}).get("data") or []
                if isinstance(item, dict)
            ]
        return entry.to_json(with_files=with_files)
    data = container.http.fetch_json(project.MODRINTH_PROJECT.format(id=project_id))
    entry = project.from_modrinth(data or {})
    if with_files:
        files = container.http.fetch_json(project.MODRINTH_VERSIONS.format(id=project_id))
        entry.files = [
            project.file_from_modrinth(item) for item in files or [] if isinstance(item, dict)
        ]
    return entry.to_json(with_files=with_files)


def _curseforge(container, kind: str, query: str, game_version: str, loader: str, page: int):
    if not container.settings.get_str("CurseForgeKey"):
        raise RuntimeError(container.text("errors.curseforgeKey"))
    params: dict[str, Any] = {
        "gameId": 432,
        "classId": project.CLASS_IDS.get(kind, 6),
        "sortField": 2,
        "sortOrder": "desc",
        "pageSize": PAGE_SIZE,
        "index": page * PAGE_SIZE,
    }
    if query:
        params["searchFilter"] = query
    if game_version:
        params["gameVersion"] = game_version
    if loader and loader in project.LOADER_IDS:
        params["modLoaderType"] = project.LOADER_IDS[loader]
    url = project.CURSEFORGE_SEARCH + "?" + urllib.parse.urlencode(params)
    data = container.http.fetch_json(url)
    return [
        project.from_curseforge(item)
        for item in (data or {}).get("data") or []
        if isinstance(item, dict)
    ]


def _modrinth(container, kind: str, query: str, game_version: str, loader: str, page: int):
    facets: list[list[str]] = [[f"project_type:{project.MODRINTH_TYPES.get(kind, 'mod')}"]]
    if game_version:
        facets.append([f"versions:{game_version}"])
    if loader:
        facets.append([f"categories:{loader}"])
    params: dict[str, Any] = {
        "limit": PAGE_SIZE,
        "offset": page * PAGE_SIZE,
        "index": "relevance" if query else "downloads",
        "facets": json.dumps(facets),
    }
    if query:
        params["query"] = query
    url = project.MODRINTH_SEARCH + "?" + urllib.parse.urlencode(params)
    data = container.http.fetch_json(url)
    return [
        project.from_modrinth(item)
        for item in (data or {}).get("hits") or []
        if isinstance(item, dict)
    ]


def _dedupe(entries: list[project.Project]) -> list[project.Project]:
    """Keep one entry per project, preferring the one with more downloads."""
    seen: dict[str, project.Project] = {}
    for entry in entries:
        key = (entry.slug or entry.title or entry.project_id).lower()
        current = seen.get(key)
        if current is None or entry.downloads > current.downloads:
            seen[key] = entry
    return list(seen.values())


def _score(entry: project.Project, kind: str, has_query: bool) -> float:
    weight = PLATFORM_WEIGHT.get(kind, {}).get(entry.platform, 1)
    base = float(entry.downloads) * weight
    if has_query:
        return base / 9.0 + (1.0 if entry.categories else 0.0)
    return base
