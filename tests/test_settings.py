"""The launcher's own settings store."""

from __future__ import annotations

import os

from mc_launcher.container import Container
from mc_launcher.settings.store import SettingsStore
from tests.support import FakeHost


def _store():
    host = FakeHost()
    container = Container(host=host, data_dir=host.data_dir)
    store = SettingsStore(container)
    store.activate()
    return store


def test_defaults_come_from_the_declarations():
    store = _store()
    assert store.get_int("LaunchArgumentIndieV2") == 4
    assert store.get_str("LaunchArgumentInfo") == "PCL"


def test_patch_writes_and_reports():
    store = _store()
    values = store.patch({"LaunchRamCustom": 20})
    assert values["LaunchRamCustom"] == 20
    assert os.path.isfile(store._global_path())


def test_null_resets_to_the_default():
    store = _store()
    store.patch({"LaunchRamCustom": 30})
    store.patch({"LaunchRamCustom": None})
    assert store.get_int("LaunchRamCustom") == 15


def test_unknown_key_is_refused():
    store = _store()
    try:
        store.patch({"NoSuchSetting": 1})
    except KeyError:
        return
    raise AssertionError("an undeclared key must be refused")


def test_instance_values_are_separate():
    store = _store()
    store.patch({"VersionRamCustom": 8}, "instance-a")
    assert store.instance_int("instance-a", "VersionRamCustom") == 8
    assert store.get_int("LaunchRamCustom") == 15
