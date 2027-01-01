"""Narrow adapter from launcher domain ports to the released HostClient API."""
from __future__ import annotations

import hashlib
import threading
import uuid
from collections import deque
from typing import Any

from hanafubuki_sdk import HostClient
from mc_launcher.errors import REQUEST_FAILED, RpcError

TYPE_ID = "io.github.licyk.minecraft-launcher:minecraft"


def project(snapshot: dict) -> dict:
    inst, install = snapshot.get("instance", {}), snapshot.get("install", {})
    if install.get("type") != TYPE_ID:
        raise RpcError(REQUEST_FAILED, "Not a Minecraft instance")
    path = snapshot.get("installDir") or inst.get("installDir")
    if not isinstance(path, str) or not path:
        raise RpcError(REQUEST_FAILED, "Instance location missing")
    return {"id": inst["id"], "name": inst.get("name", ""), "type": TYPE_ID,
            "path": path, "components": inst.get("componentPaths") or {},
            "running": False}


class EventStream:
    """Bounded invalidation/event log; each subscriber independently advances."""
    def __init__(self):
        self.condition = threading.Condition()
        self.seq = 0
        self.events = deque(maxlen=128)
        self.closed = False

    def send(self, value):
        with self.condition:
            self.seq += 1
            self.events.append((self.seq, value))
            self.condition.notify_all()

    def close(self):
        with self.condition:
            self.closed = True
            self.condition.notify_all()


class BridgeHost:
    def __init__(self, client: HostClient, stream: EventStream):
        self.client, self.stream = client, stream
        self.data_dir = client.data_dir
        self.initialize_params = {"dataDir": self.data_dir}

    def _invoke(self, fn, *args, **kwargs):
        try:
            return fn(*args, **kwargs)
        except (RuntimeError, ValueError, OSError, TypeError) as exc:
            # Host errors can contain URL/capability or credentials. Do not copy.
            raise RpcError(REQUEST_FAILED, "Host Bridge request failed") from exc

    def host_info(self):
        info = self._invoke(self.client.host_info)
        prefs = info.get("preferences") or {}
        return {"platform": info.get("platform"), "locale": prefs.get("locale"),
                "instancesDir": prefs.get("instancesDir"), "network": prefs.get("network") or {}}

    def storage_path(self):
        return {"path": self.data_dir}

    def log(self, level, message):
        pass

    def instances_get(self, params):
        snap = self._invoke(self.client.instances_get, params["id"])
        return project(snap)

    def instances_of_type(self, params=None):
        rows = self._invoke(self.client.instances_of_type, TYPE_ID)
        return {"instances": [project(s) for s in rows if s.get("install", {}).get("type") == TYPE_ID]}

    def operation_snapshot(self, instance_id):
        snap = self._invoke(self.client.instances_get, instance_id)
        project(snap)
        identity = snap["install"].get("instanceIdentity")
        revision = snap["instance"].get("configRevision")
        if not isinstance(identity, str) or not identity or type(revision) is not int:
            raise RpcError(REQUEST_FAILED, "Instance identity or revision unavailable")
        return snap, identity, revision

    def run_operation(self, instance_id, operation, values):
        _, identity, revision = self.operation_snapshot(instance_id)
        values = {key: value for key, value in values.items() if key not in
                  {"expectedInstanceIdentity", "expectedConfigRevision", "expectedTypeId"}}
        result = self._invoke(self.client.instances_run_operation, instance_id, operation, values,
                              expected_instance_identity=identity, expected_config_revision=revision,
                              expected_type_id=TYPE_ID)
        if not isinstance(result, dict) or "result" not in result:
            raise RpcError(REQUEST_FAILED, "Host operation returned no result")
        return result["result"]

    def instance_configuration(self, instance_id):
        snap = self._invoke(self.client.instances_get, instance_id)
        project(snap)
        return {"values": snap["install"].get("spec") or {},
                "launchValues": snap["instance"].get("launchValues") or {}}

    def instances_import(self, params):
        if params["type"] != TYPE_ID:
            raise RpcError(REQUEST_FAILED, "Invalid instance type")
        snap = self._invoke(self.client.instances_import, {
            "name": params["name"], "type": TYPE_ID, "installDir": params["path"],
            "componentPaths": params["componentPaths"], "spec": params["values"],
            "externalComponents": params.get("externalComponents", [])})
        return project(snap)

    @staticmethod
    def _key(account, field):
        return "minecraft:" + hashlib.sha256(account.encode("utf-8")).hexdigest() + ":" + field

    def credentials_get(self, account, key):
        return self._invoke(self.client.credentials_get, self._key(account, key))
    
    def credentials_set(self, account, key, value):
        self._invoke(self.client.credentials_set, self._key(account, key), value)

    def credentials_delete(self, account, key):
        self._invoke(self.client.credentials_delete, self._key(account, key))

    def auth_begin(self):
        session = self._invoke(self.client.auth_begin, loopback=False)
        return session["id"]

    def auth_open(self, url):
        self._invoke(self.client.auth_open, url)

    def auth_end(self, session_id):
        self._invoke(self.client.auth_end, session_id)

    def tasks_begin(self, title, instance_id=None):
        task_id = TYPE_ID + ":" + uuid.uuid4().hex
        record = self._invoke(self.client.tasks_begin, title, task_id=task_id)
        return record["id"]

    def tasks_update(self, task_id, completed, total=None):
        progress = max(0, min(1, completed / total)) if total else None
        self._invoke(self.client.tasks_update, task_id, progress=progress)

    def tasks_finish(self, task_id, status, error=None):
        self._invoke(self.client.tasks_finish, task_id, status=status,
                     message="Launcher operation failed" if error else None)

    def emit_state(self, state):
        self.stream.send({"event": "state"})

    def emit_frame(self, frame, event, payload=None, instance_id=None):
        self.stream.send({"event": "frame", "frame": frame, "name": event, "payload": payload,
                          "instanceId": instance_id})

    def ui_notify(self, params):
        self.stream.send({"event": "notice", "notice": params})

    def ui_progress(self, params):
        self.stream.send({"event": "progress", "progress": params})
