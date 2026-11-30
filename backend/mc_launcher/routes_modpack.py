"""The launcher frames' modpack routes."""

from __future__ import annotations

from typing import Any

from hanafubuki_extension import INVALID_PARAMS, REQUEST_FAILED, RpcError

from mc_launcher.app import route
from mc_launcher.instance import registry
from mc_launcher.state import publish


def _instance(backend, params: dict[str, Any], context: dict[str, Any]):
    instance_id = str(params.get("instanceId") or (context or {}).get("instanceId") or "")
    model = registry.find(backend.container, instance_id)
    if model is None:
        raise RpcError(REQUEST_FAILED, backend.container.text("errors.unknownInstance"))
    return model


@route("modpack.inspect")
def modpack_inspect(backend, frame: str, params: dict[str, Any], context: dict[str, Any]):
    from mc_launcher.download import modpack_install

    path = params.get("path")
    if not isinstance(path, str) or not path.strip():
        raise RpcError(INVALID_PARAMS, backend.container.text("errors.modpackPathRequired"))
    return modpack_install.inspect(backend.container, path.strip())


@route("modpack.install")
def modpack_install_route(backend, frame: str, params: dict[str, Any], context: dict[str, Any]):
    from mc_launcher.download import modpack_install

    path = params.get("path")
    if not isinstance(path, str) or not path.strip():
        raise RpcError(INVALID_PARAMS, backend.container.text("errors.modpackPathRequired"))
    model = _instance(backend, params, context)
    result = modpack_install.install(
        backend.container, path.strip(), model.core, overwrite=bool(params.get("overwrite"))
    )
    publish(backend.container)
    return result


@route("modpack.export")
def modpack_export(backend, frame: str, params: dict[str, Any], context: dict[str, Any]):
    from mc_launcher.resources import export

    model = _instance(backend, params, context)
    path = export.export_modpack(
        backend.container, model, str(params.get("path") or ""), include_assets=bool(params.get("includeAssets"))
    )
    return {"path": path, "index": export.read_export(path)}


@route("compat.check")
def compat_check(backend, frame: str, params: dict[str, Any], context: dict[str, Any]):
    """The install page's warnings for one combination of components."""
    from mc_launcher.download import compat

    minecraft = str(params.get("minecraftVersion") or "")
    loader = str(params.get("loaderType") or "vanilla")
    loader_version = str(params.get("loaderVersion") or "")
    fabric_version = str(params.get("fabricVersion") or "")
    warnings: list[str] = []
    for problem in (
        compat.optifine_problem(minecraft, loader, loader_version),
        compat.fabric_api_problem(minecraft, fabric_version),
        compat.optifabric_problem(minecraft, fabric_version),
    ):
        if problem:
            warnings.append(problem)
    if not compat.loader_supports(minecraft, loader):
        warnings.append("loaderUnsupported")
    return {"warnings": warnings, "drop": compat.drop(minecraft)}
