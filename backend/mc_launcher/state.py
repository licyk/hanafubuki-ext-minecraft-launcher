"""The launcher's whole UI state, as one snapshot, and the settings routes."""

from __future__ import annotations

import os
from typing import Any

from mc_launcher.errors import INVALID_PARAMS, RpcError

from mc_launcher.app import route


def public_values(values):
    """Keep bearer/refresh tokens and API keys out of unsolicited state."""
    result = dict(values)
    entries = result.get("LoginMsJson")
    if isinstance(entries, dict):
        result["LoginMsJson"] = {
            name: {key: record.get(key) for key in ("type", "uuid")}
            for name, record in entries.items() if isinstance(record, dict)
        }
    # The settings view uses a write-only input for this value.
    if "CurseForgeKey" in result:
        result["CurseForgeKey"] = ""
    if "Proxy" in result:
        result["Proxy"] = ""
    return result


def build_state(container, context: dict[str, Any] | None = None) -> dict[str, Any]:
    """What every launcher frame shows: folders, the selected version, accounts."""
    settings = container.settings
    state: dict[str, Any] = {
        "platform": container.platform,
        "locale": container.locale,
        "instancesDir": container.instances_dir,
        "strings": container.strings,
        "settings": {"global": public_values(settings.values(None)) if settings else {}},
        "folders": container.folders.snapshot() if container.folders else {"list": [], "selected": ""},
        "launch": container.launch.snapshot() if container.launch else None,
        "downloads": container.downloads.snapshot() if container.downloads else {"jobs": [], "speed": 0},
    }
    instance_id = (context or {}).get("instanceId")
    if instance_id:
        from mc_launcher.instance import registry

        instance = registry.find(container, instance_id)
        state["instance"] = instance.summary() if instance else None
        if settings:
            state["settings"]["instance"] = settings.values(instance_id)
    return state


def publish(container) -> None:
    if container.events:
        container.events.poke()


@route("state")
def read_state(backend, frame: str, params: dict[str, Any], context: dict[str, Any]):
    return build_state(backend.container, context)


@route("settings.get")
def settings_get(backend, frame: str, params: dict[str, Any], context: dict[str, Any]):
    instance_id = params.get("instanceId") or context.get("instanceId")
    settings = backend.container.settings
    return {
        "values": public_values(settings.values(instance_id)),
        "declared": settings.declared(instance_id),
        "scope": "instance" if instance_id else "global",
    }


@route("settings.patch")
def settings_patch(backend, frame: str, params: dict[str, Any], context: dict[str, Any]):
    patch = params.get("patch")
    if not isinstance(patch, dict):
        raise RpcError(INVALID_PARAMS, "`patch` is not an object")
    instance_id = params.get("instanceId") or context.get("instanceId")
    try:
        values = backend.container.settings.patch(patch, instance_id)
    except KeyError as error:
        raise RpcError(INVALID_PARAMS, f"unknown setting `{error.args[0]}`") from error
    except ValueError as error:
        raise RpcError(INVALID_PARAMS, str(error)) from error
    publish(backend.container)
    return {"values": public_values(values)}


@route("settings.reset")
def settings_reset(backend, frame: str, params: dict[str, Any], context: dict[str, Any]):
    keys = params.get("keys")
    if not isinstance(keys, list):
        raise RpcError(INVALID_PARAMS, "`keys` is not a list")
    instance_id = params.get("instanceId") or context.get("instanceId")
    backend.container.settings.reset([str(key) for key in keys], instance_id)
    publish(backend.container)
    return {"values": public_values(backend.container.settings.values(instance_id))}


@route("folders.list")
def folders_list(backend, frame: str, params: dict[str, Any], context: dict[str, Any]):
    return backend.container.folders.snapshot()


@route("folders.add")
def folders_add(backend, frame: str, params: dict[str, Any], context: dict[str, Any]):
    path = params.get("path")
    if not isinstance(path, str) or not path.strip():
        raise RpcError(INVALID_PARAMS, "`path` is not text")
    result = backend.container.folders.add(path.strip())
    publish(backend.container)
    return result


@route("folders.select")
def folders_select(backend, frame: str, params: dict[str, Any], context: dict[str, Any]):
    path = params.get("path")
    if not isinstance(path, str):
        raise RpcError(INVALID_PARAMS, "`path` is not text")
    result = backend.container.folders.select(path)
    publish(backend.container)
    return result


@route("folders.remove")
def folders_remove(backend, frame: str, params: dict[str, Any], context: dict[str, Any]):
    path = params.get("path")
    if not isinstance(path, str):
        raise RpcError(INVALID_PARAMS, "`path` is not text")
    result = backend.container.folders.remove(path)
    publish(backend.container)
    return result


@route("ping")
def ping(backend, frame: str, params: dict[str, Any], context: dict[str, Any]):
    return {"ok": True, "dataDir": backend.container.data_dir}


def default_minecraft_dir(container) -> str:
    """Where a new installation starts: the host's instances folder or ``~/.minecraft``."""
    candidate = container.instances_dir
    if candidate and os.path.isdir(candidate):
        return candidate
    return os.path.join(os.path.expanduser("~"), ".minecraft")
