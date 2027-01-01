"""Scanning a mods folder, enabling and disabling, and queueing an update."""

from __future__ import annotations

import os
import tempfile

from mc_launcher.resources import local_mods


class _Model:
    def __init__(self, game: str) -> None:
        self.game_path = game


class _Downloads:
    def __init__(self) -> None:
        self.jobs: list[dict[str, object]] = []

    def enqueue(self, **options) -> str:
        self.jobs.append(options)
        return "job-1"


def _game(files: dict[str, str]) -> str:
    game = os.path.realpath(tempfile.mkdtemp())
    mods = os.path.join(game, "mods")
    os.makedirs(mods, exist_ok=True)
    for name, content in files.items():
        with open(os.path.join(mods, name), "w", encoding="utf-8") as handle:
            handle.write(content)
    return game


def test_scan_lists_enabled_and_disabled_files():
    game = _game({"sodium.jar": "x", "iris.jar.disabled": "y", "notes.txt": "z"})
    entries = local_mods.scan(_Model(game))
    names = {entry["file"]: entry["enabled"] for entry in entries}
    assert names == {"sodium.jar": True, "iris.jar.disabled": False}


def test_disable_renames_the_file():
    game = _game({"sodium.jar": "x"})
    path = os.path.join(game, "mods", "sodium.jar")
    local_mods.set_enabled(None, _Model(game), path, False)
    assert os.path.isfile(os.path.join(game, "mods", "sodium.jar.disabled"))
    assert not os.path.exists(path)


def test_enable_restores_the_name():
    game = _game({"sodium.jar.disabled": "x"})
    path = os.path.join(game, "mods", "sodium.jar.disabled")
    local_mods.set_enabled(None, _Model(game), path, True)
    assert os.path.isfile(os.path.join(game, "mods", "sodium.jar"))


def test_delete_removes_both_copies():
    game = _game({"sodium.jar": "x", "sodium.jar.disabled": "y"})
    local_mods.delete(None, _Model(game), os.path.join(game, "mods", "sodium.jar"), permanent=True)
    assert not os.path.exists(os.path.join(game, "mods", "sodium.jar"))
    assert not os.path.exists(os.path.join(game, "mods", "sodium.jar.disabled"))


class _Container:
    def __init__(self) -> None:
        self.downloads = _Downloads()

    def text(self, key: str, **values: object) -> str:
        return key


def test_queue_update_targets_the_new_name():
    game = _game({"sodium-1.jar": "x"})
    container = _Container()
    entry = local_mods.scan(_Model(game))[0]
    entry["online"] = {
        "url": "https://example.invalid/sodium-2.jar",
        "fileName": "sodium-2.jar",
        "sha1": "a" * 40,
        "size": 10,
    }
    target = local_mods.queue_update(container, _Model(game), entry)
    assert target.endswith("sodium-2.jar")
    assert container.downloads.jobs[0]["url"].endswith("sodium-2.jar")


def test_resource_targets_land_in_their_folders():
    game = os.path.realpath(tempfile.mkdtemp())
    model = _Model(game)
    assert local_mods.target_path(model, "mod", "x.jar").endswith(os.path.join("mods", "x.jar"))
    assert local_mods.target_path(model, "shader", "x.zip").endswith(
        os.path.join("shaderpacks", "x.zip")
    )


def test_resource_target_rejects_escape_and_symlink(tmp_path):
    import pytest
    game = tmp_path / "game"
    game.mkdir()
    with pytest.raises(ValueError):
        local_mods.target_path(_Model(str(game)), "mod", "../outside.jar")
    with pytest.raises(ValueError):
        local_mods.target_path(_Model(str(game)), "mod", "nested\\bad.jar")
    outside = tmp_path / "outside"
    outside.mkdir()
    try:
        (game / "mods").symlink_to(outside, target_is_directory=True)
    except OSError:
        pytest.skip("Symlink creation unavailable")
    with pytest.raises(ValueError):
        local_mods.target_path(_Model(str(game)), "mod", "x.jar")
    assert not list(outside.iterdir())
