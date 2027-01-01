"""Exercise the actual SDK HTTP backend and provider hooks against an isolated Host Bridge."""
from __future__ import annotations

import json
import threading
import urllib.error
import urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import pytest
from hanafubuki_sdk import HostClient
from mc_launcher.bridge import TYPE_ID
from mc_launcher.transport import MinecraftApp
from tests.support import fixture, make_version_folder

TOKEN = "fixture-host-token"


@pytest.fixture
def service(tmp_path, monkeypatch):
    calls = []
    snapshots = []
    creds = {}

    class Host(BaseHTTPRequestHandler):
        def log_message(self, *_):
            pass

        def do_POST(self):
            assert self.headers["Authorization"] == f"Bearer {TOKEN}"
            req = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
            method, payload = req["method"], req["payload"]
            calls.append(method)
            assert req["extensionId"] == TYPE_ID.split(":")[0]
            result = {}
            if method == "host.info":
                result = {"appVersion": "0.5.4", "platform": "linux",
                          "preferences": {"locale": "en", "instancesDir": str(tmp_path / "mc")}}
            elif method == "instances.register_type":
                assert payload["descriptor"]["name"] == "minecraft"
                assert payload["providerUrl"].startswith("http://127.0.0.1:")
                result = {"typeId": TYPE_ID}
            elif method == "instances.of_type":
                assert payload["typeId"] == TYPE_ID
                result = snapshots
            elif method == "instances.get":
                result = next(s for s in snapshots if s["instance"]["id"] == payload["instanceId"])
            elif method == "instances.import":
                assert payload["type"] == TYPE_ID
                snap = {"instance": {"id": "test", "configRevision": 1, "componentPaths": {
                    n: {"path": p, "external": n in payload["externalComponents"]} for n, p in payload["componentPaths"].items()}},
                    "installDir": payload["installDir"], "install": {"type": TYPE_ID, "spec": payload["spec"], "instanceIdentity": "fixture-identity"}}
                snapshots.append(snap)
                result = snap
            elif method == "instances.run_operation":
                assert payload["expectedInstanceIdentity"] == "fixture-identity"
                assert payload["expectedConfigRevision"] == 1
                assert payload["expectedTypeId"] == TYPE_ID
                snapshot = next(s for s in snapshots if s["instance"]["id"] == payload["instanceId"])
                values = {**payload["values"], **{key: payload[key] for key in (
                    "expectedInstanceIdentity", "expectedConfigRevision", "expectedTypeId")}}
                loc = {"id": payload["instanceId"], "root": snapshot["installDir"],
                       "components": snapshot["instance"]["componentPaths"]}
                req = urllib.request.Request(f"http://127.0.0.1:{app.port}/{app.capability}/provider/operation",
                    data=json.dumps({"typeId": TYPE_ID, "operation": payload["operation"], "values": values,
                                     "instance": loc, "taskId": "fixture-task"}).encode(),
                    headers={"Content-Type": "application/json"})
                try:
                    with urllib.request.urlopen(req, timeout=5) as response:
                        result = {"operationId": "fixture-task", **json.load(response)}
                except urllib.error.HTTPError:
                    self.send_response(400)
                    self.end_headers()
                    return
            elif method == "credentials.get":
                result = {"value": creds.get(payload["key"])}
            elif method == "credentials.set":
                creds[payload["key"]] = payload["value"]
            elif method == "credentials.delete":
                creds.pop(payload["key"], None)
            elif method == "tasks.begin":
                result = {"id": payload["id"]}
            raw = json.dumps({"result": result}).encode()
            self.send_response(200)
            self.send_header("Content-Length", str(len(raw)))
            self.end_headers()
            self.wfile.write(raw)

    bridge = ThreadingHTTPServer(("127.0.0.1", 0), Host)
    bridge_worker = threading.Thread(target=bridge.serve_forever, daemon=True)
    bridge_worker.start()
    app = MinecraftApp(HostClient(TYPE_ID.split(":")[0], 0, str(tmp_path),
                                  f"http://127.0.0.1:{bridge.server_address[1]}", TOKEN))
    server = app.create_server()
    worker = threading.Thread(target=server.serve_forever, daemon=True)
    worker.start()
    app.activate()
    base = f"http://127.0.0.1:{app.port}"

    def request(path, data=None, token=TOKEN, origin=None):
        headers = {}
        if data is not None:
            headers["Content-Type"] = "application/json"
        if token:
            headers["Authorization"] = "Bearer " + token
        if origin:
            headers["Origin"] = origin
        req = urllib.request.Request(base + path, headers=headers,
                                     data=json.dumps(data).encode() if data is not None else None)
        try:
            with urllib.request.urlopen(req, timeout=5) as response:
                return response.status, json.load(response)
        except urllib.error.HTTPError as error:
            return error.code, json.load(error)

    def rpc(method, params=None, **kwargs):
        return request("/rpc", {"method": method, "payload": {"params": params or {}, **kwargs}})

    try:
        yield app, calls, rpc, request, tmp_path, snapshots, creds
    finally:
        app.backend.deactivate(app.bridge)
        app.stream.close()
        server.shutdown()
        server.server_close()
        bridge.shutdown()
        bridge.server_close()
        worker.join(timeout=2)
        bridge_worker.join(timeout=2)


def test_native_activation_and_rpc(service):
    app, calls, rpc, request, tmp, *_ = service
    assert "instances.register_type" in calls
    assert request("/health", token=None)[0] == 200
    assert rpc("ping")[1]["result"]["dataDir"] == str(tmp)
    assert rpc("settings.patch", {"patch": {"LaunchRamCustom": 22}})[1]["result"]["values"]["LaunchRamCustom"] == 22
    assert rpc("no.such.method")[1]["code"] == -32602
    assert request("/rpc", {"method": "state"}, token=None)[0] == 401
    assert request("/rpc", {"method": "state"}, origin="https://attacker.example")[0] == 401
    assert rpc("state")[1]["result"]["folders"] is not None


def test_instance_import_and_provider(service, monkeypatch):
    app, calls, rpc, request, tmp, snaps, creds = service
    root = tmp / "mc"
    make_version_folder(str(root), "1.20.1", fixture("version-vanilla.json"))
    rpc("folders.add", {"path": str(root)})
    cards = rpc("versions.list")[1]["result"]["cards"]
    assert any(card["name"] == "1.20.1" for card in cards)
    core = root / "versions" / "1.20.1"
    assert rpc("versions.import", {"name": "1.20.1", "gamePath": str(core)})[0] == 400
    result = rpc("versions.import", {"name": "1.20.1", "gamePath": str(root)})[1]["result"]
    assert snaps[0]["instance"]["componentPaths"]["game"] == {"path": str(root), "external": True}
    assert result["id"] == "test"
    rpc("folders.remove", {"path": str(root)})
    assert rpc("versions.list")[1]["result"]["cards"][0]["id"] == "test"
    assert rpc("instances.detail", {"instanceId": "test"})[1]["result"]["registered"]
    assert "instances.import" in calls
    prefix = f"/{app.capability}/provider/"
    loc = {"id": "test", "root": snaps[0]["installDir"], "components": snaps[0]["instance"]["componentPaths"]}
    data = {"typeId": TYPE_ID, "values": {"minecraftVersion": "1.20.1", "loaderType": "vanilla"}, "instance": loc}
    assert request(prefix + "validate_spec", data, token=None) == (200, {})
    assert request(prefix + "validate_spec", data, origin="http://tauri.localhost")[0] == 403
    assert request("/provider/validate_spec", data)[0] == 403
    from mc_launcher.download import loaders, mojang
    monkeypatch.setattr(loaders, "versions_for", lambda *_: [])
    monkeypatch.setattr(mojang, "version_ids", lambda _: ["1.20.1"])
    monkeypatch.setattr(mojang, "version_json", lambda *_: fixture("version-vanilla.json"))
    assert request(prefix + "install_options", {**data, "source": "minecraftVersions"}, token=None)[1][0]["value"] == "1.20.1"
    assert request(prefix + "install_plan", {**data, "kind": "install"}, token=None)[1][0]["kind"] == "write-file"
    assert request(prefix + "argument_profile", data, token=None)[0] == 200
    assert request(prefix + "launch_options", data, token=None)[1]["minecraftVersions"] == ["1.20.1"]
    assert request(prefix + "launch_check", data, token=None)[0] == 200
    assert request(prefix + "launch_plan", data, token=None)[0] == 400
    monkeypatch.setattr(mojang, "manifest", lambda _: {"versions": [{"type": "release", "id": "1.21"}]})
    assert request(prefix + "check_update", data, token=None)[1]["hasUpdate"] is True


def test_credentials_and_sse(service):
    app, calls, rpc, request, tmp, snaps, creds = service
    app.backend.container.accounts.store({"type": "ms", "name": "Fixture", "uuid": "uuid",
                                          "refreshToken": "synthetic-refresh"}, token="synthetic-access")
    assert set(creds.values()) == {"synthetic-refresh", "synthetic-access"}
    data = rpc("state")[1]["result"]
    assert "synthetic-refresh" not in json.dumps(data)
    assert "synthetic-access" not in json.dumps(data)
    req = urllib.request.Request(f"http://127.0.0.1:{app.port}/stream",
                                 headers={"Authorization": f"Bearer {TOKEN}"})
    with urllib.request.urlopen(req, timeout=5) as response:
        assert response.readline().startswith(b"data: ")
        assert response.readline() == b"\n"
        app.stream.send({"event": "state"})
        assert response.readline().startswith(b"data: ")


def test_exclusive_provider_mutations_and_cancellation(service):
    app, calls, rpc, request, tmp, snaps, _ = service
    root = tmp / "mc"
    make_version_folder(str(root), "1.20.1", fixture("version-vanilla.json"))
    rpc("folders.add", {"path": str(root)})
    assert rpc("versions.import", {"name": "1.20.1"})[0] == 200
    mods = root / "mods"
    mods.mkdir()
    mod = mods / "test.jar"
    mod.write_bytes(b"mock mod")
    outside = tmp / "outside.jar"
    outside.write_bytes(b"untouched")
    assert rpc("mods.setEnabled", {"instanceId": "test", "path": str(outside), "enabled": False})[0] == 400
    assert outside.read_bytes() == b"untouched"
    assert rpc("mods.setEnabled", {"instanceId": "test", "path": str(mod), "enabled": False})[0] == 200
    assert not mod.exists()
    disabled = mods / "test.jar.disabled"
    assert disabled.read_bytes() == b"mock mod"
    assert "instances.run_operation" in calls
    assert rpc("mods.delete", {"instanceId": "test", "path": str(disabled), "permanent": True})[0] == 400
    assert disabled.exists()
    assert rpc("mods.delete", {"instanceId": "test", "path": str(disabled), "permanent": "false", "confirmed": True})[0] == 400
    assert disabled.exists()
    assert rpc("settings.patch", {"instanceId": "test", "patch": {"VersionArgumentIndieV2": True}})[0] == 200
    assert rpc("settings.get", {"instanceId": "test"})[1]["result"]["values"]["VersionArgumentIndieV2"] is True
    prefix = f"/{app.capability}/provider/"
    data = {"typeId": TYPE_ID, "operation": "mods.setEnabled", "taskId": "cancelled-fixture",
            "instance": {"id": "test", "root": snaps[0]["installDir"],
                         "components": snaps[0]["instance"]["componentPaths"]},
            "values": {"path": str(disabled), "enabled": True,
                       "expectedInstanceIdentity": "fixture-identity", "expectedConfigRevision": 1,
                       "expectedTypeId": TYPE_ID}}
    assert request(prefix + "operation_cancel", {"typeId": TYPE_ID, "operation": data["operation"],
                   "taskId": data["taskId"]}, token=None)[0] == 200
    assert request(prefix + "operation", data, token=None)[0] == 400
    assert disabled.exists()
    stale = {**data, "taskId": "stale", "values": {**data["values"], "expectedConfigRevision": 0}}
    assert request(prefix + "operation", stale, token=None)[0] == 400
    wrong_path = {**data, "taskId": "wrong-path", "instance": {**data["instance"], "root": str(root)}}
    assert request(prefix + "operation", wrong_path, token=None)[0] == 400
    assert request(prefix + "operation", data, origin="http://tauri.localhost")[0] == 403
    with app.operations.mutation_lock:
        assert request(prefix + "operation", {**data, "taskId": "busy"}, token=None)[0] == 400
    assert disabled.exists()
    assert rpc("mods.delete", {"instanceId": "test", "path": str(disabled), "permanent": True, "confirmed": True})[0] == 200
    assert not disabled.exists()
    assert rpc("instances.delete", {"instanceId": "test", "permanent": True})[0] == 400
    assert root.is_dir() and outside.exists()
