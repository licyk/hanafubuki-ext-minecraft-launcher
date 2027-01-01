"""The backend answers its frames through the Handler."""

from __future__ import annotations

import json
import os

from mc_launcher.app import Backend
from mc_launcher.container import Container
from mc_launcher.settings.store import SettingsStore
from tests.support import FakeHost, fixture, make_version_folder


def _backend(tmp_path=None):
    host = FakeHost()
    container = Container(host=host, data_dir=host.data_dir)
    container.settings = SettingsStore(container)
    container.settings.activate()
    backend = Backend(container)
    backend._build_modules()
    from mc_launcher.app import load_routes
    from mc_launcher.state import build_state

    load_routes()
    container.events.bind(lambda: build_state(container))
    return backend, host, container


def test_ping_answers_the_data_directory():
    backend, host, container = _backend()
    assert backend.frame_call(None, "launcher", "ping", {}, {})["dataDir"] == host.data_dir


def test_settings_get_declares_its_keys():
    backend, host, container = _backend()
    answer = backend.frame_call(None, "launcher", "settings.get", {}, {})
    assert answer["scope"] == "global"
    assert "LaunchRamCustom" in answer["values"]
    assert answer["declared"]["LaunchRamCustom"]["kind"] == "int"


def test_settings_patch_writes_through_the_frame():
    backend, host, container = _backend()
    answer = backend.frame_call(None, "launcher", "settings.patch", {"patch": {"LaunchRamCustom": 22}}, {})
    assert answer["values"]["LaunchRamCustom"] == 22


def test_unknown_frame_method_is_invalid():
    from mc_launcher.errors import RpcError

    backend, host, container = _backend()
    try:
        backend.frame_call(None, "launcher", "no.such.method", {}, {})
    except RpcError as error:
        assert error.code == -32602
        return
    raise AssertionError("an unknown method must be invalid")


def test_version_list_reads_the_selected_folder():
    backend, host, container = _backend()
    root = os.path.join(host.data_dir, "mc")
    make_version_folder(root, "1.20.1", fixture("version-vanilla.json"))
    container.folders.add(root)
    answer = backend.frame_call(None, "launcher", "versions.list", {}, {})
    assert answer["folder"] == root
    names = [card["name"] for card in answer["cards"]]
    assert "1.20.1" in names


def test_version_detail_reads_one_version():
    backend, host, container = _backend()
    root = os.path.join(host.data_dir, "mc")
    make_version_folder(root, "1.20.1", fixture("version-vanilla.json"))
    container.folders.add(root)
    detail = backend.frame_call(None, "launcher", "versions.detail", {"name": "1.20.1"}, {})
    assert detail["version"] == "1.20.1"
    assert detail["registered"] is False


def test_import_registers_the_version():
    backend, host, container = _backend()
    root = os.path.join(host.data_dir, "mc")
    make_version_folder(root, "1.20.1", fixture("version-vanilla.json"))
    container.folders.add(root)
    game = os.path.join(root, "versions", "1.20.1", "game")
    os.makedirs(game)
    result = backend.frame_call(None, "launcher", "versions.import", {"name": "1.20.1", "gamePath": game}, {})
    assert result["id"].startswith("imported-")
    assert len(host.instances) == 1


def test_folders_add_and_select(tmp_path=None):
    backend, host, container = _backend()
    root = os.path.join(host.data_dir, "mc2")
    os.makedirs(os.path.join(root, "versions"), exist_ok=True)
    added = backend.frame_call(None, "launcher", "folders.add", {"path": root}, {})
    assert added["selected"] == root
    listed = backend.frame_call(None, "launcher", "folders.list", {}, {})
    assert any(folder["path"] == root for folder in listed["list"])


def test_state_answers_native_home_status():
    backend, host, container = _backend()
    state = backend.frame_call(None, "launcher", "state", {}, {})
    assert "folders" in state and "launch" in state
    assert state["launch"]["running"] is False


def test_bulk_import_preserves_shared_game_root(tmp_path):
    backend, host, container = _backend()
    root = tmp_path / ".minecraft"
    make_version_folder(str(root), "1.20.1", fixture("version-vanilla.json"))
    make_version_folder(str(root), "1.20.2", fixture("version-vanilla.json"))
    (root / "saves").mkdir()
    (root / "saves" / "keep.txt").write_text("shared data", encoding="utf-8")
    result = backend.frame_call(None, "launcher", "instances.importFolder", {"path": str(root)}, {})
    assert len(result["imported"]) == 2 and not result["failures"]
    for row in host.instances.values():
        assert row["components"]["game"] == {"path": str(root.resolve()), "external": True}
        assert not row["components"]["core"]["external"]
    assert (root / "saves" / "keep.txt").read_text("utf-8") == "shared data"
