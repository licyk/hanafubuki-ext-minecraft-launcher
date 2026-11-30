"""The launcher frames' download routes."""

from __future__ import annotations

import os
from typing import Any

from hanafubuki_extension import INVALID_PARAMS, REQUEST_FAILED, RpcError

from mc_launcher.app import route
from mc_launcher.state import publish


@route("downloads.list")
def downloads_list(backend, frame: str, params: dict[str, Any], context: dict[str, Any]):
    return backend.container.downloads.snapshot()


@route("downloads.cancel")
def downloads_cancel(backend, frame: str, params: dict[str, Any], context: dict[str, Any]):
    job_id = params.get("id")
    if not isinstance(job_id, str):
        raise RpcError(INVALID_PARAMS, "`id` is not text")
    backend.container.downloads.cancel(job_id)
    return backend.container.downloads.snapshot()


@route("downloads.cancelAll")
def downloads_cancel_all(backend, frame: str, params: dict[str, Any], context: dict[str, Any]):
    backend.container.downloads.cancel_all()
    return backend.container.downloads.snapshot()


@route("versions.minecraft")
def versions_minecraft(backend, frame: str, params: dict[str, Any], context: dict[str, Any]):
    """The Minecraft versions a new instance may choose."""
    from mc_launcher.download import mojang

    try:
        return {"versions": mojang.version_ids(backend.container)}
    except Exception as error:  # noqa: BLE001 - reported to the page, not raised as a fault
        raise RpcError(REQUEST_FAILED, backend.container.text("errors.manifest", error=error)) from error


@route("versions.loaders")
def versions_loaders(backend, frame: str, params: dict[str, Any], context: dict[str, Any]):
    from mc_launcher.download import loaders

    loader = params.get("loader")
    minecraft = params.get("minecraftVersion")
    if not isinstance(loader, str) or not isinstance(minecraft, str):
        raise RpcError(INVALID_PARAMS, "`loader` or `minecraftVersion` is not text")
    try:
        return {"versions": loaders.versions_for(backend.container, loader, minecraft)}
    except Exception as error:  # noqa: BLE001
        raise RpcError(REQUEST_FAILED, str(error)) from error


@route("downloads.fix")
def downloads_fix(backend, frame: str, params: dict[str, Any], context: dict[str, Any]):
    from mc_launcher.instance import registry
    from mc_launcher.launch import fix

    instance_id = str(params.get("instanceId") or context.get("instanceId") or "")
    model = registry.find(backend.container, instance_id)
    if model is None:
        raise RpcError(REQUEST_FAILED, backend.container.text("errors.unknownInstance"))
    return {"notice": fix.fix_files(backend.container, model)}


@route("instances.importFolder")
def instances_import_folder(backend, frame: str, params: dict[str, Any], context: dict[str, Any]):
    """Register every version folder of a `.minecraft` the user picked."""
    from mc_launcher.instance.routes import import_folder

    root = params.get("path")
    if not isinstance(root, str) or not root.strip():
        raise RpcError(INVALID_PARAMS, "`path` is not text")
    root = os.path.abspath(root.strip())
    versions_dir = os.path.join(root, "versions")
    if not os.path.isdir(versions_dir):
        raise RpcError(REQUEST_FAILED, backend.container.text("errors.noVersions", path=root))
    imported: list[dict[str, Any]] = []
    failures: list[dict[str, Any]] = []
    for name in sorted(os.listdir(versions_dir), key=str.lower):
        path = os.path.join(versions_dir, name)
        if not os.path.isdir(path):
            continue
        try:
            imported.append(import_folder(backend.container, path, name))
        except RpcError as error:
            failures.append({"name": name, "error": error.message})
    publish(backend.container)
    return {"imported": imported, "failures": failures}


@route("mods.list")
def mods_list(backend, frame: str, params: dict[str, Any], context: dict[str, Any]):
    from mc_launcher.instance import registry
    from mc_launcher.resources import local_mods

    model = registry.find(backend.container, str(context.get("instanceId") or params.get("instanceId") or ""))
    if model is None:
        raise RpcError(REQUEST_FAILED, backend.container.text("errors.unknownInstance"))
    return {"mods": local_mods.scan(model)}


@route("mods.setEnabled")
def mods_set_enabled(backend, frame: str, params: dict[str, Any], context: dict[str, Any]):
    from mc_launcher.instance import registry
    from mc_launcher.resources import local_mods

    model = registry.find(backend.container, str(context.get("instanceId") or ""))
    if model is None:
        raise RpcError(REQUEST_FAILED, backend.container.text("errors.unknownInstance"))
    path = params.get("path")
    enabled = params.get("enabled")
    if not isinstance(path, str) or not isinstance(enabled, bool):
        raise RpcError(INVALID_PARAMS, "`path` or `enabled` is not valid")
    try:
        local_mods.set_enabled(backend.container, model, path, enabled)
    except (OSError, FileExistsError) as error:
        raise RpcError(REQUEST_FAILED, str(error)) from error
    return {"mods": local_mods.scan(model)}


@route("mods.delete")
def mods_delete(backend, frame: str, params: dict[str, Any], context: dict[str, Any]):
    from mc_launcher.instance import registry
    from mc_launcher.resources import local_mods

    model = registry.find(backend.container, str(context.get("instanceId") or ""))
    if model is None:
        raise RpcError(REQUEST_FAILED, backend.container.text("errors.unknownInstance"))
    path = params.get("path")
    if not isinstance(path, str):
        raise RpcError(INVALID_PARAMS, "`path` is not text")
    local_mods.delete(backend.container, model, path, bool(params.get("permanent")))
    return {"mods": local_mods.scan(model)}


@route("mods.checkUpdates")
def mods_check_updates(backend, frame: str, params: dict[str, Any], context: dict[str, Any]):
    from mc_launcher.instance import registry
    from mc_launcher.resources import local_mods

    model = registry.find(backend.container, str(context.get("instanceId") or ""))
    if model is None:
        raise RpcError(REQUEST_FAILED, backend.container.text("errors.unknownInstance"))
    entries = local_mods.scan(model)
    from mc_launcher.resources import match

    matched = match.attach_online(backend.container, model, entries)
    return {"mods": entries, "matched": matched}


@route("mods.update")
def mods_update(backend, frame: str, params: dict[str, Any], context: dict[str, Any]):
    from mc_launcher.instance import registry
    from mc_launcher.resources import local_mods

    model = registry.find(backend.container, str(context.get("instanceId") or ""))
    if model is None:
        raise RpcError(REQUEST_FAILED, backend.container.text("errors.unknownInstance"))
    path = params.get("path")
    if not isinstance(path, str):
        raise RpcError(INVALID_PARAMS, "`path` is not text")
    entries = local_mods.scan(model)
    entry = next((item for item in entries if item["path"] == path), None)
    if entry is None:
        raise RpcError(REQUEST_FAILED, backend.container.text("errors.modNotFound"))
    if not entry.get("online"):
        raise RpcError(REQUEST_FAILED, backend.container.text("errors.modNotMatched"))
    try:
        target = local_mods.queue_update(backend.container, model, entry)
    except ValueError as error:
        raise RpcError(REQUEST_FAILED, str(error)) from error
    return {"queued": target}
