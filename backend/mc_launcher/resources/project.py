"""A CurseForge or Modrinth project, and the files it publishes."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

CURSEFORGE_SEARCH = "https://api.curseforge.com/v1/mods/search"
CURSEFORGE_MOD = "https://api.curseforge.com/v1/mods"
CURSEFORGE_FILES = "https://api.curseforge.com/v1/mods/{id}/files"
MODRINTH_SEARCH = "https://api.modrinth.com/v2/search"
MODRINTH_PROJECT = "https://api.modrinth.com/v2/project/{id}"
MODRINTH_VERSIONS = "https://api.modrinth.com/v2/project/{id}/version"

CLASS_IDS = {
    "mod": 6,
    "modpack": 4471,
    "resourcepack": 12,
    "shader": 6945,
    "datapack": 6552,
}
MODRINTH_TYPES = {
    "mod": "mod",
    "modpack": "modpack",
    "resourcepack": "resourcepack",
    "shader": "shader",
    "datapack": "datapack",
}
LOADER_IDS = {"forge": 1, "fabric": 4, "neoforge": 6, "quilt": 5}


@dataclass
class File:
    """One published file of a project."""

    file_id: str = ""
    name: str = ""
    version: str = ""
    url: str = ""
    sha1: str = ""
    size: int = -1
    game_versions: list[str] = field(default_factory=list)
    loaders: list[str] = field(default_factory=list)
    release_type: str = "release"
    project_id: str = ""
    dependencies: list[str] = field(default_factory=list)

    def to_json(self) -> dict[str, Any]:
        return {
            "id": self.file_id,
            "name": self.name,
            "version": self.version,
            "url": self.url,
            "sha1": self.sha1,
            "size": self.size,
            "gameVersions": self.game_versions,
            "loaders": self.loaders,
            "releaseType": self.release_type,
            "projectId": self.project_id,
        }


@dataclass
class Project:
    """A project as the search and the detail page show it."""

    platform: str = ""
    project_id: str = ""
    slug: str = ""
    title: str = ""
    description: str = ""
    author: str = ""
    downloads: int = 0
    icon: str = ""
    categories: list[str] = field(default_factory=list)
    loaders: list[str] = field(default_factory=list)
    game_versions: list[str] = field(default_factory=list)
    url: str = ""
    files: list[File] = field(default_factory=list)

    def to_json(self, *, with_files: bool = False) -> dict[str, Any]:
        payload = {
            "platform": self.platform,
            "id": self.project_id,
            "slug": self.slug,
            "title": self.title,
            "description": self.description,
            "author": self.author,
            "downloads": self.downloads,
            "icon": self.icon,
            "categories": self.categories,
            "loaders": self.loaders,
            "gameVersions": self.game_versions,
            "url": self.url,
        }
        if with_files:
            payload["files"] = [entry.to_json() for entry in self.files]
        return payload


def from_curseforge(data: dict[str, Any]) -> Project:
    """A CurseForge project entry."""
    links = data.get("links") or {}
    categories = [
        str(entry.get("name"))
        for entry in data.get("categories") or []
        if isinstance(entry, dict) and entry.get("name")
    ]
    loaders = _loader_names(data.get("latestFilesIndexes") or [])
    versions = sorted(
        {
            str(entry.get("gameVersion"))
            for entry in data.get("latestFilesIndexes") or []
            if isinstance(entry, dict) and entry.get("gameVersion")
        }
    )
    return Project(
        platform="curseforge",
        project_id=str(data.get("id") or ""),
        slug=str(data.get("slug") or ""),
        title=str(data.get("name") or ""),
        description=str(data.get("summary") or ""),
        author=str((data.get("authors") or [{}])[0].get("name") or "")
        if isinstance(data.get("authors"), list)
        else "",
        downloads=int(data.get("downloadCount") or 0),
        icon=str(data.get("logo", {}).get("thumbnailUrl") or "")
        if isinstance(data.get("logo"), dict)
        else "",
        categories=categories,
        loaders=loaders,
        game_versions=versions,
        url=str(links.get("websiteUrl") or ""),
    )


def from_modrinth(data: dict[str, Any]) -> Project:
    """A Modrinth project entry."""
    return Project(
        platform="modrinth",
        project_id=str(data.get("project_id") or data.get("id") or ""),
        slug=str(data.get("slug") or ""),
        title=str(data.get("title") or ""),
        description=str(data.get("description") or ""),
        author=str(data.get("author") or ""),
        downloads=int(data.get("downloads") or 0),
        icon=str(data.get("icon_url") or ""),
        categories=[str(entry) for entry in data.get("categories") or []],
        loaders=[str(entry) for entry in data.get("loaders") or []],
        game_versions=[str(entry) for entry in data.get("versions") or []],
        url="https://modrinth.com/" + str(data.get("project_type") or "mod") + "/" + str(data.get("slug") or ""),
    )


def file_from_curseforge(data: dict[str, Any]) -> File:
    hashes = {entry.get("algo"): entry.get("value") for entry in data.get("hashes") or [] if isinstance(entry, dict)}
    sha1 = hashes.get(1) or hashes.get("1") or ""
    url = str(data.get("downloadUrl") or "")
    file_id = str(data.get("id") or "")
    file_name = str(data.get("fileName") or "")
    if not url and file_id and file_name:
        url = f"https://edge.forgecdn.net/files/{file_id[:4]}/{file_id[4:]}/{file_name}"
    dependencies = [
        str(entry.get("modId"))
        for entry in data.get("dependencies") or []
        if isinstance(entry, dict) and entry.get("relationType") == 3 and entry.get("modId")
    ]
    return File(
        file_id=file_id,
        name=file_name,
        version=str(data.get("displayName") or ""),
        url=url,
        sha1=str(sha1),
        size=int(data.get("fileLength") or -1),
        game_versions=[str(entry) for entry in data.get("gameVersions") or []],
        loaders=_loader_names(data.get("gameVersions") or []) or [],
        release_type={1: "release", 2: "beta", 3: "alpha"}.get(data.get("releaseType"), "release"),
        project_id=str(data.get("modId") or ""),
        dependencies=dependencies,
    )


def file_from_modrinth(data: dict[str, Any]) -> File:
    files = data.get("files") or []
    primary = next((entry for entry in files if entry.get("primary")), files[0] if files else {})
    hashes = primary.get("hashes") or {}
    return File(
        file_id=str(data.get("id") or ""),
        name=str(primary.get("filename") or ""),
        version=str(data.get("version_number") or ""),
        url=str(primary.get("url") or ""),
        sha1=str(hashes.get("sha1") or ""),
        size=int(primary.get("size") or -1),
        game_versions=[str(entry) for entry in data.get("game_versions") or []],
        loaders=[str(entry) for entry in data.get("loaders") or []],
        release_type=str(data.get("version_type") or "release"),
        project_id=str(data.get("project_id") or ""),
        dependencies=[
            str(entry.get("project_id"))
            for entry in data.get("dependencies") or []
            if isinstance(entry, dict) and entry.get("dependency_type") == "required"
        ],
    )


def _loader_names(entries: list[Any]) -> list[str]:
    names: list[str] = []
    reverse = {value: key for key, value in LOADER_IDS.items()}
    for entry in entries:
        loader = entry.get("modLoader") if isinstance(entry, dict) else None
        if isinstance(loader, int):
            name = reverse.get(loader)
            if name and name not in names:
                names.append(name)
        elif isinstance(entry, str):
            lowered = entry.lower()
            if lowered in LOADER_IDS and lowered not in names:
                names.append(lowered)
    return names
