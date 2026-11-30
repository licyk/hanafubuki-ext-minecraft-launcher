"""The home status panel: a launch card for the selected version."""

from __future__ import annotations

from typing import Any

from hanafubuki_extension import INVALID_PARAMS, RpcError


def query_block(container, panel: str, block: str, context: dict[str, Any]) -> dict[str, Any]:
    if panel != "launch":
        return {}
    if block == "status":
        return _status(container)
    return {}


def run_action(
    container,
    panel: str,
    action: str,
    values: dict[str, Any],
    context: dict[str, Any],
    row: str | None,
) -> str | None:
    if panel != "launch":
        raise RpcError(INVALID_PARAMS, f"no panel `{panel}`")
    if action == "launch":
        from mc_launcher.launch import runner

        instance_id = str(values.get("instanceId") or (context or {}).get("instanceId") or "")
        runner.start(container, instance_id)
        return container.text("notices.launching")
    if action == "stop":
        from mc_launcher.launch import runner

        runner.stop(container)
        return container.text("notices.stopping")
    raise RpcError(INVALID_PARAMS, f"no action `{action}`")


def _status(container) -> dict[str, Any]:
    launch = container.launch.snapshot() if container.launch else None
    if launch and launch.get("running"):
        return {
            "severity": "info",
            "title": container.text("panel.running"),
            "message": launch.get("stage") or "",
        }
    folders = container.folders.snapshot() if container.folders else {}
    if not folders.get("selected"):
        return {
            "severity": "warning",
            "title": container.text("panel.noFolder"),
            "message": container.text("panel.noFolderHelp"),
        }
    return {
        "severity": "success",
        "title": container.text("panel.ready"),
        "message": folders.get("selected") or "",
    }
