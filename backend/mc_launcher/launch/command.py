"""Turning a version into the command line that starts it."""

from __future__ import annotations

import os
from typing import Any

from mc_launcher.errors import REQUEST_FAILED, RpcError


def build_command(container, model) -> dict[str, Any]:
    """The argv, working directory and environment of one launch."""
    from mc_launcher.java import select
    from mc_launcher.launch import arguments, libraries
    from mc_launcher.launch.assets import ensure_asset_index

    settings = container.settings
    instance_id = model.instance_id
    version = model.version_json

    client_jar = os.path.join(model.core, version.name + ".jar")
    if not os.path.isfile(client_jar):
        raise RpcError(REQUEST_FAILED, container.text("native.clientMissing"))
    java = select.choose(container, model)
    ram = _ram(container, model)
    assets_root = os.path.join(model.game_path, "assets")
    libraries_root = os.path.join(model.game_path, "libraries")
    natives_dir = _natives_dir(model)
    classpath = libraries.classpath(version, libraries_root)
    if not classpath:
        raise RpcError(REQUEST_FAILED, container.text("errors.noLibraries"))
    if any(not os.path.isfile(path) for path in classpath.split(os.pathsep)):
        raise RpcError(REQUEST_FAILED, container.text("native.librariesMissing"))
    classpath = os.pathsep.join((classpath, client_jar))
    from mc_launcher.launch import natives

    natives.extract(version, libraries_root, natives_dir)

    asset_index = ensure_asset_index(container, version, assets_root)
    values = {
        "natives_directory": natives_dir,
        "launcher_name": "Hanafubuki",
        "launcher_version": "0.1.0",
        "classpath": classpath,
        "classpath_separator": os.pathsep,
        "library_directory": libraries_root,
        "auth_player_name": _player_name(container, model),
        "auth_uuid": _uuid(container, model),
        "auth_access_token": _token(container, model),
        "user_type": "msa",
        "version_name": model.name,
        "game_directory": model.game_path,
        "assets_root": assets_root,
        "game_assets": os.path.join(assets_root, "virtual", "legacy"),
        "assets_index_name": asset_index,
        "version_type": str(version.merged.get("type") or "release"),
        "user_properties": "{}",
    }
    resolution = _resolution(container)
    values.update(resolution)

    launch_values = _launch_values(container, model)
    jvm = arguments.jvm_arguments(
        version=version,
        values=values,
        java=java,
        ram=ram,
        settings=settings,
        instance_settings=lambda key, default=None: container.settings.instance_value(instance_id, key, default),
        launch_values=launch_values,
        natives_dir=natives_dir,
    )
    game = arguments.game_arguments(
        version=version,
        values=values,
        extra=str(launch_values.get("extraGame") or ""),
        fullscreen=False,
        server=_server(launch_values),
        version_release=version.release_time(),
    )
    argv = [java["path"], *jvm, version.main_class(), *game]
    env = _environment(java, model)
    return {"argv": argv, "cwd": model.game_path, "env": env}


def _natives_dir(model) -> str:
    path = os.path.join(model.core, model.name + "-natives")
    os.makedirs(path, exist_ok=True)
    return path


def _resolution(container) -> dict[str, Any]:
    settings = container.settings
    window_type = settings.get_int("LaunchArgumentWindowType")
    if window_type == 3:
        width = max(1, settings.get_int("LaunchArgumentWindowWidth"))
        height = max(1, settings.get_int("LaunchArgumentWindowHeight"))
    else:
        width, height = 854, 480
    return {
        "resolution_width": width,
        "resolution_height": height,
        "fullscreen": window_type == 0,
    }


def _ram(container, model) -> int:
    """Megabytes of heap, PCL's default being computed from the mod count."""
    from mc_launcher.launch.memory import heap_megabytes

    return heap_megabytes(container, model)


def _launch_values(container, model) -> dict[str, Any]:
    instance_id = model.instance_id
    settings = container.settings
    mode = settings.instance_int(instance_id, "VersionArgumentJavaV2")
    return {
        "account": settings.get_str("LoginLegacyName"),
        "javaMode": {2: "instance", 3: "fixed"}.get(mode, "auto"),
        "javaPath": settings.instance_str(instance_id, "VersionArgumentJavaSelect"),
        "extraGame": settings.instance_str(instance_id, "VersionAdvanceGame")
        or settings.get_str("LaunchAdvanceGame"),
        "server": settings.instance_str(instance_id, "VersionServerEnter"),
        "title": settings.instance_str(instance_id, "VersionArgumentTitle")
        or settings.get_str("LaunchArgumentTitle"),
    }


def _server(launch_values: dict[str, Any]) -> str:
    return str(launch_values.get("server") or "").strip()


def _player_name(container, model) -> str:
    account = container.accounts.current() if container.accounts else None
    if account is None:
        raise RpcError(REQUEST_FAILED, container.text("errors.noAccount"))
    return account.get("name") or "Player"


def _uuid(container, model) -> str:
    account = container.accounts.current() if container.accounts else None
    return (account or {}).get("uuid") or ""


def _token(container, model) -> str:
    account = container.accounts.current() if container.accounts else None
    return (account or {}).get("accessToken") or ""


def _environment(java: dict[str, Any], model) -> dict[str, str]:
    env: dict[str, str] = {}
    java_home = os.path.dirname(os.path.dirname(java["path"]))
    if java_home:
        env["JAVA_HOME"] = java_home
    return env
