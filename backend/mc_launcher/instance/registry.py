"""Finding an instance by id, with the host as the only source of truth."""

from __future__ import annotations

from typing import Any

from mc_launcher.errors import RpcError

from mc_launcher.instance.model import MinecraftInstance, instance_from_view

TYPE_ID = "io.github.licyk.minecraft-launcher:minecraft"
_CACHE: dict[str, MinecraftInstance] = {}


def find(container, instance_id: str) -> MinecraftInstance | None:
    """One instance of this extension's type, from the host."""
    if not instance_id:
        return None
    if container.host is None:
        return _CACHE.get(instance_id)
    try:
        view = container.host.instances_get({"id": instance_id})
    except RpcError:
        return None
    if not isinstance(view, dict) or not view.get("id") or view.get("type") != TYPE_ID:
        return None
    cached = _CACHE.get(instance_id)
    if cached is not None and cached.root == (view.get("path") or "") and cached.components == (
        view.get("components") or {}
    ):
        return cached
    instance = instance_from_view(view)
    _CACHE[instance_id] = instance
    return instance


def from_view(view: dict[str, Any]) -> MinecraftInstance:
    return instance_from_view(view)


def list_all(container) -> list[MinecraftInstance]:
    """Every instance of this extension's type."""
    try:
        result = container.host.instances_of_type({"type": TYPE_ID})
    except RpcError:
        return []
    instances = result.get("instances") if isinstance(result, dict) else None
    if not isinstance(instances, list):
        return []
    return [instance_from_view(view) for view in instances if isinstance(view, dict) and view.get('type') == TYPE_ID]


def forget(instance_id: str) -> None:
    _CACHE.pop(instance_id, None)
