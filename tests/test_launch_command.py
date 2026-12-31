"""Building the launch command for a version folder."""

from __future__ import annotations

import os
import tempfile

import pytest

from mc_launcher.container import Container
from mc_launcher.launch import command, precheck
from mc_launcher.launch.crash import analyze
from mc_launcher.settings.store import SettingsStore
from tests.support import fixture, make_version_folder


class _Accounts:
    def current(self):
        return {"name": "Tester", "uuid": "0" * 32, "accessToken": "token"}


class _Model:
    def __init__(self, core: str) -> None:
        self.core = core
        self.name = os.path.basename(core)
        self.instance_id = "instance-1"
        self.components = {
            "core": {"path": core},
            "game": {"path": core},
            "java": {"path": ""},
        }
        self._json = None

    @property
    def version_json(self):
        from mc_launcher.instance.json_merge import VersionJson

        if self._json is None:
            self._json = VersionJson.load(self.core, self.name)
        return self._json

    @property
    def game_path(self) -> str:
        return self.core

    @property
    def java_dir(self) -> str:
        return self.components.get("java", {}).get("path", "")

    def summary(self):
        return {"name": self.name, "version": self.version_json.vanilla_name(), "loaders": {}}


def _container():
    container = Container(data_dir=tempfile.mkdtemp())
    container.settings = SettingsStore(container)
    container.settings.activate()
    container.accounts = _Accounts()
    container.strings = {"en": {}}
    container.http = _Http()
    return container


class _Http:
    """Stands in for the asset index, which a launch reads once."""

    def fetch_text(self, url: str, **_: object) -> str:
        return '{"objects": {}}'


def test_command_uses_the_instance_java(monkeypatch):
    root = tempfile.mkdtemp()
    core = make_version_folder(root, "1.20.1", fixture("version-vanilla.json"))
    java_dir = os.path.join(core, "java", "bin")
    os.makedirs(java_dir)
    java = os.path.join(java_dir, "java.exe" if os.name == "nt" else "java")
    with open(java, "w", encoding="utf-8") as handle:
        handle.write("")
    model = _Model(core)
    model.components["java"] = {"path": os.path.join(core, "java")}
    container = _container()
    container.settings.patch({"VersionArgumentJavaV2": 2}, "instance-1")

    from mc_launcher.java import detect

    monkeypatch.setattr(
        detect, "check", lambda path, timeout=20.0: {"path": path, "version": "21.0.1", "encoding": "UTF-8", "folder": ""}
    )
    from mc_launcher.launch import libraries
    from mc_launcher.errors import RpcError
    with pytest.raises(RpcError):
        command.build_command(container, model)
    jar = os.path.join(core, model.version_json.name + ".jar")
    with open(jar, "wb") as handle:
        handle.write(b"synthetic-client-file")
    with pytest.raises(RpcError):
        command.build_command(container, model)
    # Test command assembly only; fake files are not executable game assets.
    for path in libraries.classpath(model.version_json, os.path.join(core, "libraries")).split(os.pathsep):
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "wb") as handle:
            handle.write(b"synthetic-library")
    plan = command.build_command(container, model)
    assert jar in next(arg for arg in plan["argv"] if jar in arg)
    assert plan["argv"][0] == java
    assert "net.minecraft.client.main.Main" in plan["argv"]
    assert any(argument.startswith("-Xmx") for argument in plan["argv"])


def test_preflight_refuses_a_missing_version_folder():
    from mc_launcher.errors import RpcError

    container = _container()
    try:
        precheck.preflight(container, {}, {}, {"id": "nope"})
    except RpcError:
        return
    raise AssertionError("an unknown instance must be refused")


def test_crash_rules_name_the_cause():
    assert "Java" in analyze(["java.lang.UnsupportedClassVersionError: x"])
    assert "内存" in analyze(["java.lang.OutOfMemoryError: Java heap space"]) or "memory" in analyze(
        ["java.lang.OutOfMemoryError: Java heap space"]
    )
    assert analyze(["nothing wrong here"]) == ""
