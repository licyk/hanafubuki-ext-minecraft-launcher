"""Short instance mutations under the host's v2 exclusive operation lease.

The extension also serializes these operations with its direct JVM and download
queue entry points. Long jobs retain their existing asynchronous lifecycle;
starting a job is not represented as a host lease over the worker's lifetime.
"""
from __future__ import annotations

from collections import OrderedDict
from pathlib import Path
import threading

from mc_launcher.bridge import TYPE_ID, project
from mc_launcher.errors import INVALID_PARAMS, REQUEST_FAILED, RpcError
from mc_launcher.instance import registry
from mc_launcher.resources import local_mods

BOUNDED = {"mods.setEnabled", "mods.delete", "settings.patch", "settings.reset"}
LONG_LOCAL = {"launch.start", "downloads.fix", "instances.manage", "modpack.install",
              "mods.update", "resources.download"}


def _checked_path(path: str, *, must_exist: bool = True) -> Path:
    value = Path(path)
    if not value.is_absolute() or any(part.is_symlink() or getattr(part, "is_junction", lambda: False)()
                                       for part in (value, *value.parents)):
        raise RpcError(INVALID_PARAMS, "Unsafe instance path")
    return value.resolve(strict=must_exist)


def _checked_mod(model, value) -> str:
    if not isinstance(value, str):
        raise RpcError(INVALID_PARAMS, "Invalid mod path")
    mods = _checked_path(str(Path(model.game_path) / "mods"))
    path = _checked_path(value)
    if not path.is_file() or not path.is_relative_to(mods) or not local_mods.is_mod_name(path.name):
        raise RpcError(INVALID_PARAMS, "Mod must belong to this instance's mods directory")
    return str(path)


class OperationController:
    def __init__(self, backend, bridge):
        self.backend, self.bridge = backend, bridge
        self.mutation_lock = threading.Lock()
        self.cancel_lock = threading.Lock()
        self.active: dict[str, tuple[str, threading.Event]] = {}
        self.cancelled: OrderedDict[str, str] = OrderedDict()

    def _idle(self):
        c = self.backend.container
        # Only one extension JVM can run, and multiple instances may share game
        # roots. A per-instance host lease cannot protect other running versions.
        if c.launch.snapshot()["running"] or c.downloads.has_active():
            raise RpcError(REQUEST_FAILED, "Stop Minecraft and finish or cancel active downloads first")

    def local_call(self, frame, method, params, context):
        if not self.mutation_lock.acquire(blocking=False):
            raise RpcError(REQUEST_FAILED, "Another Minecraft operation is active")
        try:
            if method == "instances.manage" and params.get("operation") in {"open-folder", "check-mod-updates", "export-modpack"}:
                pass
            elif method in {"downloads.fix", "resources.download", "mods.update"} or (
                    method == "instances.manage" and params.get("operation") == "fix-files"):
                if self.backend.container.launch.snapshot()["running"]:
                    raise RpcError(REQUEST_FAILED, "Stop Minecraft before modifying its files")
            else:
                self._idle()
            if method == "modpack.install" and params.get("overwrite") and params.get("confirmed") is not True:
                raise RpcError(INVALID_PARAMS, "Confirm overwriting the modpack target first")
            if method == "instances.manage" and params.get("operation") == "install-modpack":
                values = params.get("values") or {}
                if values.get("overwrite") and values.get("confirmed") is not True:
                    raise RpcError(INVALID_PARAMS, "Confirm overwriting the modpack target first")
            return self.backend.frame_call(self.bridge, frame, method, params, context)
        finally:
            self.mutation_lock.release()

    def cancel(self, data):
        task, method = data.get("taskId"), data.get("operation")
        if not isinstance(task, str) or not task or method not in BOUNDED:
            raise ValueError("Invalid cancellation")
        with self.cancel_lock:
            active = self.active.get(task)
            if active and active[0] == method:
                active[1].set()
            elif active is None:
                # Cover cancellation that reaches the server just before start.
                self.cancelled[task] = method
                while len(self.cancelled) > 128:
                    self.cancelled.popitem(last=False)
        return {"cancelled": True}

    def run(self, data):
        task, method = data.get("taskId"), data.get("operation")
        loc, values = data.get("instance"), data.get("values")
        if method not in BOUNDED or not isinstance(task, str) or not task or not isinstance(loc, dict) or not isinstance(values, dict):
            raise ValueError("Invalid operation")
        ident = loc.get("id")
        if not isinstance(ident, str) or not ident:
            raise ValueError("Missing instance ID")
        cancelled = threading.Event()
        with self.cancel_lock:
            if task in self.active:
                raise ValueError("Duplicate operation")
            if self.cancelled.pop(task, None) == method:
                cancelled.set()
            self.active[task] = (method, cancelled)
        try:
            if not self.mutation_lock.acquire(blocking=False):
                raise RpcError(REQUEST_FAILED, "Another Minecraft operation is active")
            try:
                self._idle()
                # Re-read identity, revision and all component paths here, after
                # the host has acquired its lock; reject stale queued operations.
                snapshot, identity, revision = self.bridge.operation_snapshot(ident)
                if (values.get("expectedInstanceIdentity") != identity or
                        values.get("expectedConfigRevision") != revision or
                        values.get("expectedTypeId") != TYPE_ID):
                    raise RpcError(REQUEST_FAILED, "Instance identity or revision changed")
                model = registry.from_view(project(snapshot))
                if model is None or _checked_path(model.root) != _checked_path(loc["root"]):
                    raise ValueError("Instance location changed")
                parts = loc.get("components")
                if not isinstance(parts, dict) or set(parts) != set(model.components):
                    raise ValueError("Instance components changed")
                for name, part in parts.items():
                    if _checked_path(part["path"], must_exist=False) != _checked_path(model.components[name]["path"], must_exist=False):
                        raise ValueError("Instance components changed")
                params = dict(values)
                params["instanceId"] = ident
                if method.startswith("mods."):
                    params["path"] = _checked_mod(model, params.get("path"))
                    if method == "mods.delete":
                        if params.get("confirmed") is not True:
                            raise RpcError(INVALID_PARAMS, "Confirm mod deletion first")
                        if type(params.get("permanent", False)) is not bool:
                            raise RpcError(INVALID_PARAMS, "Invalid permanent deletion flag")
                if cancelled.is_set():
                    raise RpcError(REQUEST_FAILED, "Operation cancelled before mutation")
                result = self.backend.frame_call(self.bridge, "launcher", method, params, {"instanceId": ident})
                return {"message": "Minecraft instance operation completed", "result": result}
            finally:
                self.mutation_lock.release()
        finally:
            with self.cancel_lock:
                self.active.pop(task, None)
