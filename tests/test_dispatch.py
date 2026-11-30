"""The Handler's dispatch, exercised without a transport.

The SDK answers a call through ``_reply``; driving it directly covers the same
dispatch, method names and error mapping a real guest goes through, and it does
not need the Kardia host a process test would.
"""

from __future__ import annotations

import os
import tempfile
from typing import Any

from hanafubuki_extension.backend import _reply

from mc_launcher.app import Backend, ensure_routes
from mc_launcher.container import Container
from mc_launcher.settings.store import SettingsStore
from tests.support import FakeHost, fixture, make_version_folder


def _backend():
    host = FakeHost()
    container = Container(host=host, data_dir=host.data_dir)
    container.settings = SettingsStore(container)
    container.settings.activate()
    container.strings = {"en": {}, "zh": {}}
    backend = Backend(container)
    backend._build_modules()
    ensure_routes()
    from mc_launcher.state import build_state

    container.events.bind(lambda: build_state(container))
    return backend, host, container


def _call(backend, method: str, args: dict[str, Any]) -> dict[str, Any]:
    return _reply(backend, backend.container.host, method, args)  # type: ignore[arg-type]


def test_initialize_answers_api_2():
    backend, host, _ = _backend()
    answer = _call(backend, "initialize", {
        "protocolVersion": 2,
        "extension": {"id": "io.github.licyk.minecraft-launcher", "version": "0.1.0"},
        "permissions": {},
        "host": {"version": "0.4.18"},
        "dataDir": host.data_dir,
        "locale": "en",
    })
    assert answer["result"]["protocolVersion"] == 2
    assert "activate" in answer["result"]["hooks"]
    assert "ui" in answer["result"]["hooks"]


def test_activate_reaches_the_host():
    backend, host, _ = _backend()
    _call(backend, "initialize", {"protocolVersion": 2, "dataDir": host.data_dir, "locale": "en"})
    _call(backend, "activate", {})
    assert any("ready" in str(item) for item in host.notices)


def test_a_frame_call_is_dispatched():
    backend, host, _ = _backend()
    _call(backend, "initialize", {"protocolVersion": 2, "dataDir": host.data_dir, "locale": "en"})
    _call(backend, "activate", {})
    answer = _call(backend, "ui.frame.call", {
        "frame": "launcher",
        "method": "ping",
        "params": {},
        "context": {},
    })
    assert answer["result"]["ok"] is True


def test_a_version_list_is_dispatched():
    backend, host, container = _backend()
    _call(backend, "initialize", {"protocolVersion": 2, "dataDir": host.data_dir, "locale": "en"})
    _call(backend, "activate", {})
    root = os.path.join(host.data_dir, "mc")
    make_version_folder(root, "1.20.1", fixture("version-vanilla.json"))
    container.folders.add(root)
    answer = _call(backend, "ui.frame.call", {
        "frame": "launcher",
        "method": "versions.list",
        "params": {},
        "context": {},
    })
    assert any(card["name"] == "1.20.1" for card in answer["result"]["cards"])


def test_an_unknown_method_is_invalid_params():
    backend, host, _ = _backend()
    _call(backend, "initialize", {"protocolVersion": 2, "dataDir": host.data_dir, "locale": "en"})
    answer = _call(backend, "ui.frame.call", {
        "frame": "launcher",
        "method": "no.such.method",
        "params": {},
        "context": {},
    })
    assert answer["error"]["code"] == -32602


def test_ui_state_and_shutdown():
    backend, host, _ = _backend()
    _call(backend, "initialize", {"protocolVersion": 2, "dataDir": host.data_dir, "locale": "en"})
    _call(backend, "activate", {})
    state = _call(backend, "ui.state", {"context": {}})
    assert "folders" in state["result"]
    _call(backend, "shutdown", {})
