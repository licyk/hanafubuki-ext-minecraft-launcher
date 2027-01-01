"""Installing a modpack's overrides into a version folder."""

from __future__ import annotations

import json
import os
import tempfile
import zipfile

from mc_launcher.container import Container
from mc_launcher.download import modpack_install


def _container() -> Container:
    container = Container(data_dir=tempfile.mkdtemp())
    container.strings = {"en": {}}
    return container


def _modrinth_archive() -> str:
    path = os.path.join(tempfile.mkdtemp(), "pack.zip")
    with zipfile.ZipFile(path, "w") as bundle:
        bundle.writestr(
            "modrinth.index.json",
            json.dumps(
                {
                    "formatVersion": 1,
                    "name": "Pack",
                    "dependencies": {"minecraft": "1.20.1"},
                    "files": [],
                }
            ),
        )
        bundle.writestr("overrides/config/example.toml", "a = 1")
        bundle.writestr("overrides/mods/example.jar", "x")
    return path


def test_overrides_land_in_the_instance():
    container = _container()
    target = os.path.join(os.path.realpath(tempfile.mkdtemp()), "instance")
    result = modpack_install.install(container, _modrinth_archive(), target)
    assert result["copied"] == 2
    assert os.path.isfile(os.path.join(target, "config", "example.toml"))
    assert os.path.isfile(os.path.join(target, "mods", "example.jar"))
    assert not os.path.exists(os.path.join(target, "modrinth.index.json"))


def test_a_non_empty_target_is_refused_without_overwrite():
    from mc_launcher.errors import RpcError

    container = _container()
    target = os.path.join(os.path.realpath(tempfile.mkdtemp()), "instance")
    os.makedirs(target)
    with open(os.path.join(target, "existing.txt"), "w", encoding="utf-8") as handle:
        handle.write("x")
    try:
        modpack_install.install(container, _modrinth_archive(), target)
    except RpcError:
        return
    raise AssertionError("a non-empty target must be refused")


def test_inspect_reports_the_format():
    container = _container()
    summary = modpack_install.inspect(container, _modrinth_archive())
    assert summary["format"] == "modrinth"
    assert summary["minecraft"] == "1.20.1"
