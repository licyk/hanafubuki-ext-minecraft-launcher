"""V2 HTTP server: authenticated browser RPC/SSE and isolated provider hook capability."""
from __future__ import annotations

import hmac
import json
import secrets
import signal
import threading
from pathlib import Path
from urllib.parse import urlsplit

from hanafubuki_sdk import ExtensionApp
from mc_launcher.app import Backend
from mc_launcher.bridge import BridgeHost, EventStream, TYPE_ID
from mc_launcher.errors import RpcError, INVALID_PARAMS
from mc_launcher.instance import registry
from mc_launcher.instance.provider_ops import OperationController, BOUNDED, LONG_LOCAL

MAX_BODY = 1024 * 1024


def _descriptor():
    return json.loads((Path(__file__).parent / "descriptor.json").read_text("utf-8"))


class MinecraftApp(ExtensionApp):
    def __init__(self, host):
        super().__init__(host)
        if not host.host_token:
            raise RuntimeError("Host authentication unavailable")
        self.stream = EventStream()
        self.bridge = BridgeHost(host, self.stream)
        self.backend = Backend()
        self.capability = secrets.token_urlsafe(32)
        self.port = 0
        self.operations = OperationController(self.backend, self.bridge)

    def activate(self):
        self.backend.activate(self.bridge)
        self.host.register_instance_type({
            "id": "minecraft", "descriptor": _descriptor(),
            "providerUrl": f"http://127.0.0.1:{self.port}/{self.capability}",
        })

    def rpc_dispatch(self, body):
        method = body.get("method")
        payload = body.get("payload") or {}
        if not isinstance(payload, dict) or not isinstance(method, str):
            raise ValueError("Invalid RPC request")
        params = payload.get("params", payload)
        context = payload.get("context", {})
        frame = payload.get("frame", "launcher")
        if not isinstance(params, dict) or not isinstance(context, dict) or not isinstance(frame, str):
            raise ValueError("Invalid RPC payload")
        instance_id = params.get("instanceId") or context.get("instanceId")
        if instance_id and not registry.find(self.backend.container, instance_id):
            raise RpcError(INVALID_PARAMS, "Not a Minecraft instance")
        if context.get("instanceId") and params.get("instanceId") and context["instanceId"] != params["instanceId"]:
            raise RpcError(INVALID_PARAMS, "Scope mismatch")
        if method in {"instances.rename", "instances.delete"}:
            raise RpcError(INVALID_PARAMS, "Use the host instance lifecycle to rename or delete instances")
        if method in BOUNDED and instance_id:
            return self.bridge.run_operation(instance_id, method, params)
        # Long operations and the private JVM runner cannot be held indefinitely
        # over the host's finite HTTP operation deadline. Retain their own queue
        # and serialize dispatch against short provider operations locally.
        if method in LONG_LOCAL:
            return self.operations.local_call(frame, method, params, context)
        return self.backend.frame_call(self.bridge, frame, method, params, context)

    def provider(self, hook, data):
        if data.get("typeId") != TYPE_ID:
            raise ValueError("Unknown type")
        if hook == "operation_cancel":
            return self.operations.cancel(data)
        if hook == "operation":
            return self.operations.run(data)
        values = data.get("values", {})
        if not isinstance(values, dict):
            raise ValueError("Invalid values")
        instance = data.get("instance")
        if instance is not None:
            if not isinstance(instance, dict) or not isinstance(instance.get("components"), dict):
                raise ValueError("Invalid location")
            if not isinstance(instance.get("id"), str) or not Path(instance.get("root", "")).is_absolute():
                raise ValueError("Invalid location")
            for part in instance["components"].values():
                if not isinstance(part, dict) or not isinstance(part.get("path"), str) or not Path(part["path"]).is_absolute():
                    raise ValueError("Invalid component")
        backend = self.backend
        container = backend.container
        if hook == "validate_spec":
            return backend.validate_spec(self.bridge, TYPE_ID, values, instance)
        if hook == "install_options":
            from mc_launcher.download import mojang, loaders
            source = data.get("source")
            if source == "minecraftVersions":
                rows = mojang.version_ids(container)
            elif source in {"loaderVersions", "optifineVersions"}:
                loader = "optifine" if source == "optifineVersions" else values.get("loaderType")
                version = values.get("minecraftVersion")
                rows = loaders.versions_for(container, loader, version) if loader and version else []
            elif source == "accounts":
                rows = [account["name"] for account in container.accounts.names()]
            else:
                raise ValueError("Unknown options source")
            return [{"value": str(row), "label": str(row), "disabled": False} for row in rows]
        if instance is None:
            raise ValueError("Missing instance location")
        if hook == "install_plan":
            if data.get("kind") not in {"install", "update", "reinstall"}:
                raise ValueError("Invalid install kind")
            issues = backend.validate_spec(self.bridge, TYPE_ID, values, instance)
            if issues:
                raise RpcError(INVALID_PARAMS, "Invalid install spec")
            return backend.install_plan(self.bridge, TYPE_ID, data["kind"], values, instance)
        # Read-only hooks involving a registered instance must refer to the current
        # exact location. The install planner is intentionally pure and may receive
        # a not-yet-registered destination.
        model = registry.find(container, instance["id"])
        if model is None or Path(model.root).resolve() != Path(instance["root"]).resolve():
            raise ValueError("Instance not available")
        if hook == "launch_check":
            try:
                backend.launch_preflight(self.bridge, TYPE_ID, values, data.get("launchValues", {}), instance)
            except RpcError as exc:
                return {"title": "Minecraft", "message": exc.message,
                        "choices": [{"action": "retry", "label": container.text("panel.start")}]}
            return None
        if hook == "launch_options":
            return backend.launch_options(self.bridge, TYPE_ID, instance)
        if hook == "argument_profile":
            return {"catalog": {}, "defaults": [], "issues": {}}
        if hook == "check_update":
            return backend.check_update(self.bridge, TYPE_ID, values, instance)
        if hook == "launch_plan":
            # The descriptor has no WebUI server role: Minecraft is a desktop
            # application tracked by our own process runner, never a secret-bearing
            # host argv. Its launch/stop actions are native extension contributions.
            raise RpcError(INVALID_PARAMS, "Minecraft launches from its launcher page")
        raise ValueError("Unknown provider hook")

    def create_server(self, port=None):
        server = super().create_server(port)
        app = self
        self.port = server.server_address[1]
        base = server.RequestHandlerClass
        capability_path = f"/{self.capability}/provider/"

        class Handler(base):
            def log_message(self, *_):
                pass

            def _loopback(self):
                return self.headers.get("Host") == f"127.0.0.1:{app.port}"

            def _auth(self):
                return self._loopback() and hmac.compare_digest(
                    self.headers.get("Authorization", "").encode(),
                    ("Bearer " + app.host.host_token).encode()
                )

            def _origins(self):
                origin = self.headers.get("Origin")
                return origin is None or origin in {"http://tauri.localhost", "https://tauri.localhost", "tauri://localhost"}

            def _headers(self, status, content_type, cors=False, length=None):
                self.send_response(status)
                self.send_header("Content-Type", content_type)
                self.send_header("Cache-Control", "no-store")
                if cors and self.headers.get("Origin") and self._origins():
                    self.send_header("Access-Control-Allow-Origin", self.headers["Origin"])
                    self.send_header("Vary", "Origin")
                    self.send_header("Access-Control-Allow-Headers", "Authorization, Content-Type")
                    self.send_header("Access-Control-Allow-Methods", "GET, POST, OPTIONS")
                if length is not None:
                    self.send_header("Content-Length", str(length))
                self.end_headers()

            def _reply(self, status, value, cors=False):
                raw = json.dumps(value, ensure_ascii=False).encode("utf-8")
                self._headers(status, "application/json; charset=utf-8", cors, len(raw))
                self.wfile.write(raw)

            def do_OPTIONS(self):
                if not self._loopback() or not self._origins() or self.path not in {"/rpc", "/stream"}:
                    return self._reply(403, {"error": "Forbidden"})
                self._reply(200, {"ok": True}, True)

            def do_GET(self):
                if self.path == "/health" and self._loopback():
                    return self._reply(200, {"ok": True, "extensionId": app.host.ext_id})
                if self.path != "/stream" or not self._auth() or not self._origins():
                    return self._reply(401, {"error": "Unauthorized"}, True)
                self.connection.settimeout(15)
                self._headers(200, "text/event-stream; charset=utf-8", True)
                try:
                    with app.stream.condition:
                        seq = app.stream.seq
                    self.wfile.write(b'data: {"event":"state"}\n\n')
                    self.wfile.flush()
                    while not app.stream.closed:
                        with app.stream.condition:
                            app.stream.condition.wait_for(lambda: app.stream.seq > seq or app.stream.closed, timeout=5)
                            events = [(i, v) for i, v in app.stream.events if i > seq]
                        if not events:
                            self.wfile.write(b": heartbeat\n\n")
                        else:
                            for seq, value in events:
                                self.wfile.write(("data: " + json.dumps(value) + "\n\n").encode())
                        self.wfile.flush()
                except (OSError, ConnectionError):
                    pass

            def do_POST(self):
                rpc = self.path == "/rpc"
                provider = self.path.startswith(capability_path)
                if rpc:
                    if not self._auth() or not self._origins():
                        return self._reply(401, {"error": "Unauthorized"}, True)
                elif not provider or not self._loopback() or self.headers.get("Origin") or self.headers.get("Sec-Fetch-Site"):
                    return self._reply(403, {"error": "Forbidden"})
                try:
                    if self.headers.get_content_type() != "application/json":
                        raise ValueError("JSON request required")
                    length = int(self.headers.get("Content-Length", "0"))
                    if not 0 < length <= MAX_BODY:
                        raise ValueError("Invalid length")
                    self.connection.settimeout(15)
                    data = json.loads(self.rfile.read(length))
                    if not isinstance(data, dict):
                        raise ValueError("Invalid body")
                    result = {"result": app.rpc_dispatch(data)} if rpc else app.provider(self.path[len(capability_path):], data)
                except RpcError as error:
                    return self._reply(400, {"error": error.message, "code": error.code}, rpc)
                except (KeyError, TypeError, ValueError):
                    return self._reply(400, {"error": "Invalid request"}, rpc)
                except Exception:
                    return self._reply(500, {"error": "Minecraft launcher operation failed"}, rpc)
                self._reply(200, result, rpc)

        server.RequestHandlerClass = Handler
        return server

    def run(self, port=None):
        server = self.create_server(port)
        worker = threading.Thread(target=server.serve_forever, daemon=True)
        worker.start()
        stopped = threading.Event()
        if threading.current_thread() is threading.main_thread():
            signal.signal(signal.SIGTERM, lambda *_: stopped.set())
        try:
            self.activate()
            while worker.is_alive() and not stopped.wait(0.5):
                pass
        finally:
            self.backend.deactivate(self.bridge)
            self.stream.close()
            try:
                self.host.call("instances.unregister_type", {"id": TYPE_ID})
            except Exception:
                pass
            server.shutdown()
            server.server_close()
            worker.join(timeout=3)
