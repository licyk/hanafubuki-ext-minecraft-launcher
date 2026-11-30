"""The launcher frames' resource search routes."""

from __future__ import annotations

from typing import Any

from hanafubuki_extension import INVALID_PARAMS, REQUEST_FAILED, RpcError

from mc_launcher.app import route


@route("resources.search")
def resources_search(backend, frame: str, params: dict[str, Any], context: dict[str, Any]):
    from mc_launcher.resources import search

    platforms = params.get("platforms")
    try:
        return search.search(
            backend.container,
            kind=str(params.get("kind") or "mod"),
            query=str(params.get("query") or ""),
            game_version=str(params.get("gameVersion") or ""),
            loader=str(params.get("loader") or ""),
            platforms=[str(item) for item in platforms] if isinstance(platforms, list) else None,
            page=int(params.get("page") or 0),
        )
    except Exception as error:  # noqa: BLE001 - reported to the page
        raise RpcError(REQUEST_FAILED, str(error)) from error


@route("resources.detail")
def resources_detail(backend, frame: str, params: dict[str, Any], context: dict[str, Any]):
    from mc_launcher.resources import search

    platform = params.get("platform")
    project_id = params.get("id")
    if platform not in ("curseforge", "modrinth") or not isinstance(project_id, str):
        raise RpcError(INVALID_PARAMS, "`platform` or `id` is not valid")
    try:
        return search.detail(backend.container, platform, project_id)
    except RpcError:
        raise
    except Exception as error:  # noqa: BLE001
        raise RpcError(REQUEST_FAILED, str(error)) from error


@route("resources.download")
def resources_download(backend, frame: str, params: dict[str, Any], context: dict[str, Any]):
    """Queue a project file into the version the page is about."""
    from mc_launcher.instance import registry
    from mc_launcher.resources import local_mods

    instance_id = str(params.get("instanceId") or (context or {}).get("instanceId") or "")
    model = registry.find(backend.container, instance_id)
    if model is None:
        raise RpcError(REQUEST_FAILED, backend.container.text("errors.unknownInstance"))
    url = params.get("url")
    name = params.get("name")
    if not isinstance(url, str) or not isinstance(name, str) or not name:
        raise RpcError(INVALID_PARAMS, "`url` or `name` is not text")
    target = local_mods.target_path(model, str(params.get("kind") or "mod"), name)
    job = backend.container.downloads.enqueue(
        title=name,
        url=url,
        path=target,
        sha1=str(params.get("sha1") or ""),
        size=int(params.get("size") or -1),
    )
    return {"jobId": job, "path": target}
