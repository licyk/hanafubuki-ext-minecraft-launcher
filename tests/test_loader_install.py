"""Planning a loader installation."""

from __future__ import annotations

import json
import os
import tempfile

import pytest

from hanafubuki_extension import RpcError

from mc_launcher.download import loader_install


class _Http:
    def __init__(self) -> None:
        self.urls: list[str] = []

    def fetch_json(self, url: str, **_options: object) -> object:
        self.urls.append(url)
        return {"id": "fabric-loader-0.15.0-1.20.1", "mainClass": "net.fabricmc.loader.impl.launch.knot.KnotClient"}


class _Container:
    def __init__(self) -> None:
        self.http = _Http()
        self.strings = {"en": {"errors": {"loaderProfile": "x {error}"}, "issues": {"unknownLoader": "no {loader}"}}}
        self.locale = "en"

    def text(self, key: str, **values: object) -> str:
        text = key
        for name, value in values.items():
            text = text.replace("{" + name + "}", str(value))
        return text


class _Model:
    def __init__(self, root: str) -> None:
        self.core = root
        self.name = "1.20.1"
        self.instance_id = "i"

    @property
    def version_json(self):
        class _Version:
            def vanilla_name(self) -> str:
                return "1.20.1"

        return _Version()


def test_fabric_profile_is_read_and_written():
    container = _Container()
    root = tempfile.mkdtemp()
    core = os.path.join(root, "versions", "1.20.1")
    os.makedirs(core)
    plan = loader_install.plan(container, _Model(core), "fabric", "0.15.0", {})
    assert plan["kind"] == "profile"
    path = loader_install.write_profile(core, plan["name"], plan["json"])
    assert os.path.isfile(path)
    with open(path, encoding="utf-8") as handle:
        assert json.load(handle)["mainClass"].startswith("net.fabricmc")


def test_forge_plans_an_installer():
    container = _Container()
    core = os.path.join(tempfile.mkdtemp(), "versions", "1.20.1")
    os.makedirs(core)
    plan = loader_install.plan(container, _Model(core), "forge", "47.2.0", {})
    assert plan["kind"] == "installer"
    assert "-installer.jar" in plan["downloads"][0]["url"]
    assert "--installClient" in plan["args"]


def test_optifine_plans_an_installer():
    container = _Container()
    core = os.path.join(tempfile.mkdtemp(), "versions", "1.20.1")
    os.makedirs(core)
    plan = loader_install.plan(container, _Model(core), "optifine", "H9", {})
    assert plan["kind"] == "installer"
    assert "HD_U" in plan["downloads"][0]["url"]


def test_an_unknown_loader_is_refused():
    container = _Container()
    core = os.path.join(tempfile.mkdtemp(), "versions", "1.20.1")
    os.makedirs(core)
    with pytest.raises(RpcError):
        loader_install.plan(container, _Model(core), "quiltx", "1", {})
