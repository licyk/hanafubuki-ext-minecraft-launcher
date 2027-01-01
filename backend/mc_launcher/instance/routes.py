"""The launcher frames' version routes."""

from __future__ import annotations

import os
from typing import Any

from mc_launcher.errors import INVALID_PARAMS, REQUEST_FAILED, RpcError

from mc_launcher.app import route
from mc_launcher.instance import registry
from mc_launcher.state import publish


@route("versions.list")
def versions_list(backend, frame: str, params: dict[str, Any], context: dict[str, Any]):
    """The version folders of the selected Minecraft root, as sorted cards."""
    container = backend.container
    folders = container.folders
    entries = folders.versions()
    from mc_launcher.instance import cards as card_groups

    registered = registry.list_all(container)
    by_path = {}
    for model in registered:
        for path in (model.root, model.core):
            by_path[os.path.normcase(os.path.abspath(path))] = model
    cards: list[dict[str, Any]] = []
    for entry in entries:
        instance = by_path.get(os.path.normcase(os.path.abspath(entry["path"])))
        if instance is None:
            cards.append(
                {
                    "id": "",
                    "name": entry["name"],
                    "root": entry["path"],
                    "version": entry["name"],
                    "state": "Original",
                    "loaders": {},
                    "valid": True,
                    "registered": False,
                }
            )
            continue
        card = instance.card(container.settings)
        card["registered"] = True
        cards.append(card)
    seen = {card["id"] for card in cards if card.get("id")}
    for instance in registered:
        if instance.instance_id not in seen:
            card = instance.card(container.settings)
            card["registered"] = True
            cards.append(card)
    return {"cards": card_groups.grouped(cards), "folder": folders.current(), "cached": False}


@route("versions.detail")
def versions_detail(backend, frame: str, params: dict[str, Any], context: dict[str, Any]):
    name = params.get("name")
    if not isinstance(name, str) or not name.strip() or name in (".", "..") or os.path.basename(name) != name or any(ch in name for ch in "/\\:") :
        raise RpcError(INVALID_PARAMS, "`name` is not text")
    container = backend.container
    root = container.folders.current()
    if not root:
        raise RpcError(REQUEST_FAILED, container.text("errors.noFolder"))
    path = os.path.join(root, "versions", name)
    if not os.path.isdir(path):
        raise RpcError(REQUEST_FAILED, container.text("errors.noVersion", name=name))
    instance = _instance_for_folder(container, path)
    if instance is not None:
        detail = instance.card(container.settings)
        detail["registered"] = True
        return detail
    from mc_launcher.instance.model import MinecraftInstance

    detail = MinecraftInstance(instance_id="", root=path).card(container.settings)
    detail["registered"] = False
    return detail


@route("instances.detail")
def instances_detail(backend, frame: str, params: dict[str, Any], context: dict[str, Any]):
    """One managed instance, as the overview and the version settings read it."""
    instance_id = str(params.get("instanceId") or (context or {}).get("instanceId") or "")
    instance = registry.find(backend.container, instance_id)
    if instance is None:
        raise RpcError(REQUEST_FAILED, backend.container.text("errors.unknownInstance"))
    detail = instance.card(backend.container.settings)
    detail["registered"] = True
    return detail


@route("instances.rename")
def instances_rename(backend, frame: str, params: dict[str, Any], context: dict[str, Any]):
    from mc_launcher.instance import operations

    instance_id = str(params.get("instanceId") or (context or {}).get("instanceId") or "")
    instance = registry.find(backend.container, instance_id)
    if instance is None:
        raise RpcError(REQUEST_FAILED, backend.container.text("errors.unknownInstance"))
    name = params.get("name")
    if not isinstance(name, str):
        raise RpcError(INVALID_PARAMS, "`name` is not text")
    return operations.rename(backend.container, instance, name)


@route("instances.delete")
def instances_delete(backend, frame: str, params: dict[str, Any], context: dict[str, Any]):
    from mc_launcher.instance import operations

    instance_id = str(params.get("instanceId") or (context or {}).get("instanceId") or "")
    instance = registry.find(backend.container, instance_id)
    if instance is None:
        raise RpcError(REQUEST_FAILED, backend.container.text("errors.unknownInstance"))
    return operations.delete(backend.container, instance, bool(params.get("permanent")))


@route("instances.manage")
def instances_manage(backend, frame: str, params: dict[str, Any], context: dict[str, Any]):
    from mc_launcher.instance import operations

    instance_id = str(params.get("instanceId") or (context or {}).get("instanceId") or "")
    operation = params.get("operation")
    if not isinstance(operation, str):
        raise RpcError(INVALID_PARAMS, "`operation` is not text")
    instance = registry.find(backend.container, instance_id)
    if instance is None:
        raise RpcError(REQUEST_FAILED, backend.container.text("errors.unknownInstance"))
    view = {"id": instance.instance_id, "components": instance.components}
    return operations.manage(backend.container, operation, view, params.get("values") or {})


@route("versions.import")
def versions_import(backend, frame: str, params: dict[str, Any], context: dict[str, Any]):
    """Register a version folder as an instance of this type."""
    name = params.get("name")
    if not isinstance(name, str) or not name.strip() or name in (".", "..") or os.path.basename(name) != name or any(ch in name for ch in "/\\:") :
        raise RpcError(INVALID_PARAMS, "`name` is not text")
    container = backend.container
    root = container.folders.current()
    if not root:
        raise RpcError(REQUEST_FAILED, container.text("errors.noFolder"))
    path = os.path.join(root, "versions", name)
    if not os.path.isdir(path):
        raise RpcError(REQUEST_FAILED, container.text("errors.noVersion", name=name))
    return import_folder(container, path, name, params.get("gamePath"))


def import_folder(container, path: str, name: str, game_path: str | None = None) -> dict[str, Any]:
    """Import one version folder through the host, as a ready instance."""
    # Shared parent/sibling game roots are external so the host never deletes
    # or migrates them with a particular version. Do not follow symlink/junction
    # aliases or move files to manufacture a valid layout.
    from pathlib import Path

    def checked_dir(value):
        candidate = Path(value) if isinstance(value, str) else None
        if candidate is None or not candidate.is_absolute() or not candidate.is_dir():
            raise RpcError(INVALID_PARAMS, container.text("native.gamePathRequired"))
        if any(part.is_symlink() or getattr(part, "is_junction", lambda: False)()
               for part in (candidate, *candidate.parents)):
            raise RpcError(INVALID_PARAMS, "Symbolic link or junction in instance path")
        return candidate.resolve(strict=True)

    core = checked_dir(path)
    if not game_path:
        # Ordinary .minecraft/versions/<version> imports use the shared root.
        game_path = str(core.parent.parent if core.parent.name == "versions" else core / "game")
    resolved = checked_dir(game_path)
    if resolved == core:
        raise RpcError(INVALID_PARAMS, container.text("native.gamePathRequired"))
    isolation = resolved.is_relative_to(core)
    game = str(resolved)
    java_dir = core / "java"
    component_paths = {"core": str(core), "game": game}
    external_components = [] if isolation else ["game"]
    if java_dir.is_dir():
        component_paths["java"] = str(checked_dir(str(java_dir)))
    values = {"minecraftVersion": name, "loaderType": _loader_type(container, path, name), "isolation": bool(isolation)}
    try:
        result = container.host.instances_import(
            {
                "type": registry.TYPE_ID,
                "path": str(core),
                "name": name,
                "componentPaths": component_paths,
                "externalComponents": external_components,
                "values": values,
            }
        )
    except RpcError as error:
        raise RpcError(REQUEST_FAILED, error.message) from error
    publish(container)
    return {"id": result.get("id", ""), "name": name, "path": path}


def _loader_type(container, path: str, name: str) -> str:
    from mc_launcher.instance.model import MinecraftInstance

    try:
        loaders = MinecraftInstance(instance_id="", root=path).version_json.loaders()
    except Exception:  # noqa: BLE001 - an unreadable version is still importable
        return "vanilla"
    for key in ("forge", "neoforge", "fabric", "liteloader", "optifine"):
        if key in loaders:
            return key
    return "vanilla"


def _instance_for_folder(container, path: str):
    from mc_launcher.instance.model import MinecraftInstance

    normalised = os.path.normcase(os.path.abspath(path))
    for instance in registry.list_all(container):
        if os.path.normcase(os.path.abspath(instance.root)) == normalised:
            return instance
        if os.path.normcase(os.path.abspath(instance.core)) == normalised:
            return instance
    return None


def _sorted(cards: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """PCL's card order: starred, API, normal, unimportant, fools, errors, hidden."""
    def key(card: dict[str, Any]) -> tuple:
        card_type = card.get("displayType")
        if card.get("isStar"):
            rank = -1
        elif card_type == 1:
            rank = 6
        elif card.get("state") == "Error":
            rank = 5
        elif card.get("state") == "Fool":
            rank = 4
        elif card.get("loaders"):
            rank = 1
        elif card_type == 2:
            rank = 2
        elif card_type == 4:
            rank = 3
        else:
            rank = 2
        return (rank, str(card.get("version") or card.get("name") or ""))

    return sorted(cards, key=key)
