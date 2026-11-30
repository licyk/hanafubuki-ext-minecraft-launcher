"""Resource search: parsing, merging and the detail page."""

from __future__ import annotations

import tempfile
from typing import Any

from mc_launcher.container import Container
from mc_launcher.resources import project, search
from mc_launcher.settings.store import SettingsStore


class _Http:
    """Answers the two search APIs with a couple of projects."""

    def __init__(self) -> None:
        self.urls: list[str] = []

    def fetch_json(self, url: str, **_options: Any) -> Any:
        self.urls.append(url)
        if "curseforge" in url and "search" in url:
            return {
                "data": [
                    {
                        "id": 1,
                        "slug": "sodium",
                        "name": "Sodium",
                        "summary": "Renderer",
                        "downloadCount": 100,
                        "links": {"websiteUrl": "https://curseforge.com/x"},
                        "latestFilesIndexes": [{"gameVersion": "1.20.1", "modLoader": 4}],
                        "categories": [{"name": "Optimization"}],
                    }
                ]
            }
        if "modrinth" in url and "search" in url:
            return {
                "hits": [
                    {
                        "project_id": "abc",
                        "slug": "sodium",
                        "title": "Sodium",
                        "description": "Renderer",
                        "downloads": 500,
                        "categories": ["optimization"],
                        "versions": ["1.20.1"],
                        "project_type": "mod",
                    },
                    {
                        "project_id": "def",
                        "slug": "iris",
                        "title": "Iris",
                        "description": "Shaders",
                        "downloads": 300,
                        "project_type": "mod",
                    },
                ]
            }
        return {}


def _container() -> Container:
    container = Container(data_dir=tempfile.mkdtemp())
    container.settings = SettingsStore(container)
    container.settings.activate()
    container.strings = {"en": {"errors": {"curseforgeKey": "no key"}}}
    container.http = _Http()
    container.settings.patch({"CurseForgeKey": "test-key"})
    return container


def test_search_merges_and_keeps_the_better_entry():
    container = _container()
    answer = search.search(container, query="sodium")
    titles = {entry["title"] for entry in answer["results"]}
    assert "Sodium" in titles
    assert "Iris" in titles
    sodium = next(entry for entry in answer["results"] if entry["title"] == "Sodium")
    assert sodium["platform"] == "modrinth"


def test_search_without_a_key_reports_the_platform():
    container = _container()
    container.settings.patch({"CurseForgeKey": None})
    answer = search.search(container, platforms=["curseforge"])
    assert answer["errors"]
    assert answer["results"] == []


def test_curseforge_project_is_parsed():
    entry = project.from_curseforge(
        {
            "id": 7,
            "slug": "jei",
            "name": "JEI",
            "summary": "Items",
            "downloadCount": 9,
            "latestFilesIndexes": [{"gameVersion": "1.20.1", "modLoader": 1}],
        }
    )
    assert entry.platform == "curseforge"
    assert entry.loaders == ["forge"]
    assert entry.game_versions == ["1.20.1"]


def test_curseforge_file_builds_a_cdn_url_when_missing():
    entry = project.file_from_curseforge(
        {"id": 1234567, "fileName": "jei-1.20.1.jar", "hashes": [{"algo": 1, "value": "a" * 40}]}
    )
    assert entry.url.startswith("https://edge.forgecdn.net/files/1234/567/")
    assert entry.sha1 == "a" * 40


def test_modrinth_file_takes_the_primary_one():
    entry = project.file_from_modrinth(
        {
            "id": "v1",
            "version_number": "1.0",
            "project_id": "abc",
            "game_versions": ["1.20.1"],
            "loaders": ["fabric"],
            "dependencies": [{"project_id": "dep", "dependency_type": "required"}],
            "files": [
                {"primary": False, "filename": "other.jar", "url": "u1", "hashes": {"sha1": "b" * 40}},
                {"primary": True, "filename": "main.jar", "url": "u2", "hashes": {"sha1": "c" * 40}},
            ],
        }
    )
    assert entry.name == "main.jar"
    assert entry.sha1 == "c" * 40
    assert entry.dependencies == ["dep"]
