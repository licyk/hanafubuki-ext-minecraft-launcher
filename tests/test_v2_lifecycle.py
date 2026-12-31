import sys
import time
from pathlib import Path
from unittest.mock import patch

from mc_launcher.app import Backend
from mc_launcher.auth import ms
from mc_launcher.bridge import TYPE_ID
from tests.support import FakeHost, make_version_folder, fixture, wait_for


def test_direct_subprocess_launch_without_game_or_secrets(tmp_path):
    host = FakeHost(str(tmp_path))
    backend = Backend()
    backend.activate(host)
    c = backend.container
    core = make_version_folder(str(tmp_path), "1.20.1", fixture("version-vanilla.json"))
    host.instances["id"] = {
        "id": "id", "type": TYPE_ID, "path": str(Path(core)), "components": {"core": {"path": core}}
    }
    c.accounts.store({"type": "ms", "name": "Fixture", "uuid": "uuid"}, "fake-token")
    with patch("mc_launcher.launch.command.build_command", return_value={
        "argv": [sys.executable, "-c", "import time; print('first',flush=True); time.sleep(1); print('fake-token',flush=True); time.sleep(20)"],
        "cwd": core, "env": {},
    }):
        result = c.launch.start("id")
        assert result["instanceId"] == "id"
        assert wait_for(lambda: "[redacted]" in c.launch.snapshot()["logTail"])
        assert "fake-token" not in repr(c.launch.snapshot())
        assert wait_for(lambda: any("[redacted]" in str(state) for state in host.state))
        c.launch.stop()
        assert wait_for(lambda: not c.launch.snapshot()["running"])
    assert any(task.get("status") == "cancelled" for task in host.tasks)
    assert host.processes == []
    backend.deactivate(host)


def test_device_flow_mock_uses_host_and_no_provider_network(tmp_path, monkeypatch):
    host = FakeHost(str(tmp_path))
    events = []
    host.auth_begin = lambda: "fake-session"
    host.auth_open = lambda url: events.append(("open", url))
    host.auth_end = lambda sid: events.append(("end", sid))
    backend = Backend()
    backend.activate(host)
    c = backend.container
    responses = {
        ms.DEVICE_CODE: {"device_code": "secret-device-code", "user_code": "TEST",
                         "verification_uri": "https://www.microsoft.com/devicelogin", "interval": 1},
        ms.TOKEN: {"access_token": "fixture-oauth", "refresh_token": "fixture-refresh"},
    }
    monkeypatch.setattr(c.http, "fetch_json", lambda url, **kw: responses[url])
    monkeypatch.setattr(ms, "_exchange", lambda *_: {"name": "fixture", "uuid": "uuid", "accessToken": "fixture-mc"})
    result = ms.begin(c)
    assert result["flow"] != "secret-device-code"
    assert result["userCode"] == "TEST"
    assert events[0] == ("open", "https://www.microsoft.com/devicelogin")
    ms._FLOWS[result["flow"]]["next_poll"] = time.time() - 1
    assert ms.poll(c, result["flow"])["state"] == "done"
    assert events[-1] == ("end", "fake-session")
    assert host.credentials[("fixture", "refreshToken")] == "fixture-refresh"
    assert "fixture-refresh" not in (tmp_path / "settings.json").read_text()
    backend.deactivate(host)
