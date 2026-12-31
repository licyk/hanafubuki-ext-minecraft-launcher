"""The launcher frames' launch, account and Java routes."""

from __future__ import annotations

from typing import Any

from mc_launcher.errors import INVALID_PARAMS, RpcError

from mc_launcher.app import route
from mc_launcher.state import publish


@route("launch.start")
def launch_start(backend, frame: str, params: dict[str, Any], context: dict[str, Any]):
    from mc_launcher.launch import runner

    instance_id = str(params.get("instanceId") or "")
    return runner.start(backend.container, instance_id)


@route("launch.stop")
def launch_stop(backend, frame: str, params: dict[str, Any], context: dict[str, Any]):
    from mc_launcher.launch import runner

    runner.stop(backend.container)
    return {"stopped": True}


@route("launch.status")
def launch_status(backend, frame: str, params: dict[str, Any], context: dict[str, Any]):
    from mc_launcher.launch import runner

    return runner.runner_for(backend.container).snapshot()


@route("accounts.list")
def accounts_list(backend, frame: str, params: dict[str, Any], context: dict[str, Any]):
    accounts = backend.container.accounts.list_accounts()
    current = backend.container.accounts.current()
    return {"accounts": accounts, "current": (current or {}).get("name", "")}


@route("accounts.setOffline")
def accounts_set_offline(backend, frame: str, params: dict[str, Any], context: dict[str, Any]):
    name = params.get("name")
    if not isinstance(name, str):
        raise RpcError(INVALID_PARAMS, "`name` is not text")
    result = backend.container.accounts.set_offline(name)
    publish(backend.container)
    return result


@route("accounts.select")
def accounts_select(backend, frame: str, params: dict[str, Any], context: dict[str, Any]):
    name = params.get("name")
    if not isinstance(name, str):
        raise RpcError(INVALID_PARAMS, "`name` is not text")
    backend.container.accounts.select(name)
    publish(backend.container)
    return {"current": name}


@route("accounts.remove")
def accounts_remove(backend, frame: str, params: dict[str, Any], context: dict[str, Any]):
    name = params.get("name")
    if not isinstance(name, str):
        raise RpcError(INVALID_PARAMS, "`name` is not text")
    backend.container.accounts.remove(name)
    publish(backend.container)
    return {"accounts": backend.container.accounts.list_accounts()}


@route("accounts.msStart")
def accounts_ms_start(backend, frame: str, params: dict[str, Any], context: dict[str, Any]):
    """Begin a Microsoft device-code login; the page shows the code and polls."""
    from mc_launcher.auth import ms

    return ms.begin(backend.container)


@route("accounts.msPoll")
def accounts_ms_poll(backend, frame: str, params: dict[str, Any], context: dict[str, Any]):
    from mc_launcher.auth import ms

    flow = params.get("flow")
    if not isinstance(flow, str):
        raise RpcError(INVALID_PARAMS, "`flow` is not text")
    result = ms.poll(backend.container, flow)
    if result.get("state") == "done":
        publish(backend.container)
    return result


@route("java.list")
def java_list(backend, frame: str, params: dict[str, Any], context: dict[str, Any]):
    entries = backend.container.settings.get("JavaList") or []
    return {"java": entries}


@route("java.scan")
def java_scan(backend, frame: str, params: dict[str, Any], context: dict[str, Any]):
    from mc_launcher.java import select

    found = select.scan(backend.container)
    publish(backend.container)
    return {"java": found}


@route("java.add")
def java_add(backend, frame: str, params: dict[str, Any], context: dict[str, Any]):
    from mc_launcher.java import detect

    path = params.get("path")
    if not isinstance(path, str) or not path.strip():
        raise RpcError(INVALID_PARAMS, "`path` is not text")
    checked = detect.check(path.strip())
    if checked is None:
        raise RpcError(-32003, backend.container.text("errors.javaUnusable", path=path))
    entries = backend.container.settings.get("JavaList") or []
    entries = [entry for entry in entries if entry.get("path") != checked["path"]]
    backend.container.settings.set("JavaList", [checked, *entries])
    publish(backend.container)
    return {"java": checked}


@route("java.remove")
def java_remove(backend, frame: str, params: dict[str, Any], context: dict[str, Any]):
    path = params.get("path")
    if not isinstance(path, str):
        raise RpcError(INVALID_PARAMS, "`path` is not text")
    entries = [entry for entry in backend.container.settings.get("JavaList") or [] if entry.get("path") != path]
    backend.container.settings.set("JavaList", entries)
    removed = list(backend.container.settings.get("JavaRemovedList") or [])
    removed.append({"path": path})
    backend.container.settings.set("JavaRemovedList", removed)
    publish(backend.container)
    return {"java": entries}

@route("accounts.msCancel")
def accounts_ms_cancel(backend, frame, params, context):
    from mc_launcher.auth import ms
    flow = params.get("flow")
    if not isinstance(flow, str):
        raise RpcError(INVALID_PARAMS, "Invalid login session")
    ms.cancel(backend.container, flow)
    return {"cancelled": True}
