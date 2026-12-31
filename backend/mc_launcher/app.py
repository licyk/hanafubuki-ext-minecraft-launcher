"""The extension's Handler: routes host calls to the domain modules."""

from __future__ import annotations

import json
import os
import locale
from typing import Any

from mc_launcher.errors import INVALID_PARAMS, REQUEST_FAILED, RpcError

Host = Any

from mc_launcher.container import Container

REQUIRED_METHODS = frozenset(
    {
        "activate",
        "deactivate",
        "shutdown",
        "frame_call",
        "ui_state",
        "ui_call",
        "panel_query",
        "panel_action",
        "validate_spec",
        "install_plan",
        "launch_options",
        "launch_preflight",
        "check_update",
        "manage",
        "notification",
    }
)


class Backend:
    """The launcher backend."""

    def __init__(self, container: Container | None = None) -> None:
        self.container = container or Container()
        self._host: Host | None = None

    def activate(self, host: Host) -> None:
        self._host = host
        container = self.container
        info = host.host_info()
        params = getattr(host, "initialize_params", {}) or {}
        container.host = host
        container.platform = info.get("platform") or "windows"
        container.locale = info.get("locale") or "en"
        if container.locale == "auto":
            container.locale = locale.getlocale()[0] or "en"
        container.locale = "zh" if container.locale.lower().startswith(("zh", "chinese")) else "en"
        container.instances_dir = info.get("instancesDir") or ""
        container.data_dir = params.get("dataDir") or ""
        if not container.data_dir:
            try:
                container.data_dir = host.storage_path().get("path", "")
            except RpcError:
                container.data_dir = ""
        container.strings = _load_strings()
        self._build_modules()
        self._bind_events()
        container.settings.activate()
        host.log("info", f"minecraft launcher ready ({container.platform})")

    def deactivate(self, host: Host) -> None:
        self.container.downloads and self.container.downloads.stop()
        self.container.launch and self.container.launch.stop()
        self.container.events and self.container.events.stop()
        from mc_launcher.auth import ms
        ms.close(self.container)

    def shutdown(self, host: Host) -> None:
        self.deactivate(host)

    def _build_modules(self) -> None:
        from mc_launcher.auth.store import AccountStore
        from mc_launcher.instance.folders import FolderList
        from mc_launcher.launch.runner import runner_for
        from mc_launcher.net.client import HttpClient
        from mc_launcher.net.downloader import DownloadQueue
        from mc_launcher.settings.store import SettingsStore
        from mc_launcher.tasks.events import EventPublisher
        from mc_launcher.tasks.manager import TaskManager

        container = self.container
        container.settings = SettingsStore(container)
        container.events = EventPublisher(container)
        container.tasks = TaskManager(container)
        container.http = HttpClient(container)
        container.downloads = DownloadQueue(container)
        container.accounts = AccountStore(container)
        container.folders = FolderList(container)
        container.launch = runner_for(container)

    def _bind_events(self) -> None:
        from mc_launcher.state import build_state

        self.container.events.bind(lambda: build_state(self.container))
        load_routes()

    # ---- frame and panel calls -------------------------------------------

    def frame_call(
        self, host: Host, frame: str, method: str, params: Any, context: dict[str, Any]
    ) -> Any:
        return self._dispatch(frame, method, params or {}, context or {})

    def ui_call(self, host: Host, action: str, args: Any, context: dict[str, Any]) -> Any:
        return self._dispatch("launcher", action, args or {}, context or {})

    def _dispatch(
        self, frame: str, method: str, params: dict[str, Any], context: dict[str, Any]
    ) -> Any:
        ensure_routes()
        handler = ROUTES.get(method)
        if handler is None:
            raise RpcError(INVALID_PARAMS, f"no method `{method}`")
        return handler(self, frame, params, context)

    def panel_query(
        self, host: Host, panel: str, block: str, context: dict[str, Any]
    ) -> dict[str, Any]:
        from mc_launcher.panels import query_block

        return query_block(self.container, panel, block, context or {})

    def panel_action(
        self,
        host: Host,
        panel: str,
        action: str,
        values: dict[str, Any],
        context: dict[str, Any],
        row: str | None = None,
    ) -> str | None:
        from mc_launcher.panels import run_action

        return run_action(self.container, panel, action, values or {}, context or {}, row)

    # ---- the type this backend provides ----------------------------------

    def validate_spec(
        self, host: Host, type_id: str, values: dict[str, Any], instance: dict[str, Any] | None = None
    ) -> dict[str, str]:
        from mc_launcher.instance.spec import validate_spec

        return validate_spec(self.container, values)

    def install_plan(
        self, host: Host, type_id: str, kind: str, values: dict[str, Any], instance: dict[str, Any]
    ) -> list[dict[str, Any]]:
        from mc_launcher.download.install import install_plan

        return install_plan(self.container, kind, values, instance)

    def launch_options(self, host: Host, type_id: str, instance: dict[str, Any]) -> dict[str, list[str]]:
        from mc_launcher.launch.options import launch_options

        return launch_options(self.container, instance)

    def launch_preflight(
        self,
        host: Host,
        type_id: str,
        values: dict[str, Any],
        launch_values: dict[str, Any],
        instance: dict[str, Any],
    ) -> None:
        from mc_launcher.launch.precheck import preflight

        preflight(self.container, values, launch_values, instance)

    def check_update(
        self, host: Host, type_id: str, values: dict[str, Any], instance: dict[str, Any]
    ) -> dict[str, Any]:
        from mc_launcher.instance.update_check import check_update

        return check_update(self.container, values, instance)

    def manage(
        self,
        host: Host,
        type_id: str,
        operation: str,
        instance: dict[str, Any],
        *,
        values: dict[str, Any] | None = None,
    ) -> str | dict[str, Any] | None:
        from mc_launcher.instance.operations import manage

        return manage(self.container, operation, instance, values or {})

    def notification(self, host: Host, method: str, params: Any) -> None:
        if method == "event":
            topic = (params or {}).get("topic")
            if topic == "settings":
                self.container.settings.on_settings_event((params or {}).get("data") or {})
        elif method == "process.output":
            self.container.launch and self.container.launch.on_output(params or {})
        elif method == "process.exit":
            self.container.launch and self.container.launch.on_exit(params or {})
        elif method == "tasks.cancel":
            self.container.tasks.cancel((params or {}).get("taskId", ""))

    def ui_state(self, host: Host, context: dict[str, Any]) -> Any:
        from mc_launcher.state import build_state

        return build_state(self.container, context or {})


def _load_strings() -> dict[str, dict[str, str]]:
    """The backend's own strings, from the package's locales."""
    # `<package>/backend/mc_launcher/app.py` -> `<package>`
    root = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    locales = os.path.join(root, "locales")
    strings: dict[str, dict[str, str]] = {}
    if not os.path.isdir(locales):
        return strings
    for name in os.listdir(locales):
        if not name.endswith(".json"):
            continue
        try:
            with open(os.path.join(locales, name), encoding="utf-8") as handle:
                strings[name[:-5]] = json.load(handle)
        except (OSError, ValueError):
            continue
    return strings


def _route(name: str):
    def register(function):
        ROUTES[name] = function
        return function

    return register


ROUTES: dict[str, Any] = {}


def route(name: str):
    """Register a frame method; modules call this at import time."""
    return _route(name)


def load_routes() -> None:
    """Import the modules that register frame methods."""
    from mc_launcher import state as _state  # noqa: F401
    from mc_launcher.instance import routes as _instance_routes  # noqa: F401
    from mc_launcher import panels as _panels  # noqa: F401
    from mc_launcher import routes_download as _routes_download  # noqa: F401
    from mc_launcher import routes_launch as _routes_launch  # noqa: F401
    from mc_launcher import routes_modpack as _routes_modpack  # noqa: F401
    from mc_launcher import routes_crash as _routes_crash  # noqa: F401
    from mc_launcher import routes_resources as _routes_resources  # noqa: F401


def _business_error(message: str) -> RpcError:
    return RpcError(REQUEST_FAILED, message)


# The routes register when the package is first used, not when an instance
# activates: a frame can only call them after the backend started, but the
# Handler must answer the same set whether or not activate has run.
def ensure_routes() -> None:
    """Register the frame methods once."""
    if ROUTES:
        return
    load_routes()
