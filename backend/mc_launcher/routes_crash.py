"""The launcher frames' crash routes."""

from __future__ import annotations

from typing import Any

from hanafubuki_extension import INVALID_PARAMS, REQUEST_FAILED, RpcError

from mc_launcher.app import route
from mc_launcher.instance import registry


def _instance(backend, params: dict[str, Any], context: dict[str, Any]):
    instance_id = str(params.get("instanceId") or (context or {}).get("instanceId") or "")
    model = registry.find(backend.container, instance_id)
    if model is None:
        raise RpcError(REQUEST_FAILED, backend.container.text("errors.unknownInstance"))
    return model


@route("crash.analyze")
def crash_analyze(backend, frame: str, params: dict[str, Any], context: dict[str, Any]):
    from mc_launcher.launch import crash, crash_report

    model = _instance(backend, params, context)
    tail = [str(line) for line in (params.get("log") or [])]
    reason = crash.analyze(tail)
    return crash_report.compose(backend.container, model, tail, reason)


@route("crash.export")
def crash_export(backend, frame: str, params: dict[str, Any], context: dict[str, Any]):
    from mc_launcher.launch import crash, crash_report

    model = _instance(backend, params, context)
    path = params.get("path")
    if not isinstance(path, str) or not path.strip():
        raise RpcError(INVALID_PARAMS, "`path` is not text")
    tail = [str(line) for line in (params.get("log") or [])]
    written = crash_report.export(
        backend.container, model, tail, crash.analyze(tail), path.strip()
    )
    return {"path": written}
