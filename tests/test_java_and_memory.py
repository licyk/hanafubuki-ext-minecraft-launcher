"""Java requirements, version ranges and the memory rule."""

from __future__ import annotations

import os
import tempfile

from mc_launcher.java.requirement import for_version
from mc_launcher.launch.memory import auto_heap_gb, slider_to_gb
from mc_launcher.mcversion.compare import VersionRange, compare, java_major, tokens
from tests.support import fixture, make_version_folder


class _Model:
    def __init__(self, core: str, instance_id: str = "i") -> None:
        self.core = core
        self.instance_id = instance_id
        self.name = os.path.basename(core)
        self.components = {"core": {"path": core}, "game": {"path": core}}

    @property
    def version_json(self):
        from mc_launcher.instance.json_merge import VersionJson

        return VersionJson.load(self.core, self.name)

    @property
    def game_path(self) -> str:
        return self.core


class _Settings:
    def instance_int(self, instance_id: str, key: str) -> int:
        return 0

    def instance_str(self, instance_id: str, key: str) -> str:
        return ""

    def get_int(self, key: str) -> int:
        return 0


class _Container:
    settings = _Settings()


def test_modern_versions_need_java_21():
    root = tempfile.mkdtemp()
    core = make_version_folder(root, "1.20.1", fixture("version-vanilla.json"))
    wanted = for_version(_Container(), _Model(core))
    assert wanted.contains(21)
    assert not wanted.contains(8)


def test_old_versions_take_java_8():
    root = tempfile.mkdtemp()
    data = dict(fixture("version-vanilla.json"), id="1.12.2", releaseTime="2017-09-18T00:00:00+00:00")
    core = make_version_folder(root, "1.12.2", data)
    wanted = for_version(_Container(), _Model(core))
    assert wanted.contains(8)


def test_java_version_parsing():
    assert java_major("1.8.0_51") == 8
    assert java_major("21.0.7") == 21
    assert java_major("17") == 17


def test_version_range_parsing():
    assert VersionRange.parse(">=17 <22").describe() == ">=17 <22"
    assert VersionRange.parse("8-").contains(8)
    assert not VersionRange.parse("17").contains(8)


def test_version_compare_orders_releases():
    assert compare("1.21", "1.20.1") > 0
    assert compare("1.20.1", "1.20") > 0
    assert compare("1.20", "1.20") == 0


def test_slider_maps_to_gigabytes():
    assert round(slider_to_gb(0), 2) == 0.3
    assert slider_to_gb(50) > 30


def test_auto_heap_respects_the_floor():
    root = tempfile.mkdtemp()
    core = make_version_folder(root, "1.20.1", fixture("version-vanilla.json"))
    assert auto_heap_gb(_Model(core)) >= 0.5
