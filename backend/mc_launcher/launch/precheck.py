"""What a version must be before it starts."""

from __future__ import annotations

import os
from typing import Any

from hanafubuki_extension import REQUEST_FAILED, RpcError


def preflight(
    container, values: dict[str, Any], launch_values: dict[str, Any], instance: dict[str, Any]
) -> None:
    """Refuse a launch that PCL would refuse, with why."""
    from mc_launcher.instance import registry

    instance_id = (instance or {}).get("id")
    model = registry.find(container, instance_id) if instance_id else None
    if model is None:
        raise RpcError(REQUEST_FAILED, container.text("errors.unknownInstance"))
    core = model.core
    if not os.path.isdir(core):
        raise RpcError(REQUEST_FAILED, container.text("errors.noVersionFolder"))
    if ";" in core or "!" in core:
        raise RpcError(REQUEST_FAILED, container.text("errors.pathCharacters"))
    try:
        version = model.version_json
    except (OSError, ValueError) as error:
        raise RpcError(REQUEST_FAILED, container.text("errors.brokenVersion", error=error)) from error
    if not version.main_class():
        raise RpcError(REQUEST_FAILED, container.text("errors.noMainClass"))

    game = model.game_path
    if not os.path.isdir(game):
        raise RpcError(REQUEST_FAILED, container.text("errors.noGameFolder", path=game))
    _check_jvm(container, launch_values or {})


def _check_jvm(container, launch_values: dict[str, Any]) -> None:
    from mc_launcher.mcversion.compare import VersionRange

    mode = str(launch_values.get("javaMode") or "auto")
    if mode == "fixed":
        path = str(launch_values.get("javaPath") or "").strip()
        if not path or not os.path.isfile(path):
            raise RpcError(REQUEST_FAILED, container.text("errors.javaMissing", path=path))
    if mode == "range":
        text = str(launch_values.get("javaRange") or "").strip()
        if text and not VersionRange.parse(text).describe():
            raise RpcError(REQUEST_FAILED, container.text("errors.javaRangeInvalid", range=text))
