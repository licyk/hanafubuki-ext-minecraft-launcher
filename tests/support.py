"""A stand-in host and the fixtures the backend tests read."""

from __future__ import annotations

import json
import os
import sys
import tempfile
import time
from typing import Any

FIXTURES = os.path.join(os.path.dirname(os.path.abspath(__file__)), "fixtures")
BACKEND = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "backend")
if BACKEND not in sys.path:
    sys.path.insert(0, BACKEND)


class FakeHost:
    """Implements what the backend calls on the application, in memory."""

    protocol_version = 2

    def __init__(self, data_dir: str | None = None, platform: str = "windows") -> None:
        self.data_dir = os.path.realpath(data_dir or tempfile.mkdtemp(prefix="mc-launcher-"))
        self.platform = platform
        self.instances: dict[str, dict[str, Any]] = {}
        self.state: list[Any] = []
        self.events: list[tuple[str, str, Any]] = []
        self.notices: list[dict[str, Any]] = []
        self.progress: list[dict[str, Any]] = []
        self.processes: list[dict[str, Any]] = []
        self.tasks: list[dict[str, Any]] = []
        self.credentials: dict[tuple[str, str], str] = {}
        self.emit_count = 0
        self.initialize_params: dict[str, Any] = {"dataDir": self.data_dir, "locale": "en"}

    # ---- host API --------------------------------------------------------

    def host_info(self) -> dict[str, Any]:
        return {
            "version": "0.4.18",
            "protocolVersion": 2,
            "locale": "en",
            "platform": self.platform,
            "instancesDir": os.path.join(self.data_dir, "instances"),
            "mirrors": {"automatic": True, "pypi": {"enabled": False, "custom": None}},
        }

    def storage_path(self) -> dict[str, str]:
        return {"path": self.data_dir}

    def log(self, level: str, message: str) -> None:
        self.notices.append({"level": level, "message": message})

    def tasks_begin(self, title: str, instance_id: str | None = None) -> dict[str, str]:
        task_id = f"task-{len(self.tasks) + 1}"
        self.tasks.append({"id": task_id, "title": title, "instanceId": instance_id, "done": False})
        return {"taskId": task_id}

    def tasks_update(self, task_id: str, completed: int, total: int | None = None) -> None:
        self.tasks.append({"id": task_id, "completed": completed, "total": total})

    def tasks_finish(self, task_id: str, status: str, error: str | None = None) -> None:
        self.tasks.append({"id": task_id, "status": status, "error": error})

    def ui_notify(self, params: dict[str, Any]) -> None:
        self.notices.append(params)

    def ui_progress(self, params: dict[str, Any]) -> None:
        self.progress.append(params)

    def emit_state(self, state: Any) -> None:
        self.emit_count += 1
        self.state.append(state)

    def emit_frame(
        self, frame: str, event: str, payload: Any = None, *, instance_id: str | None = None
    ) -> None:
        self.events.append((frame, event, payload))

    def instances_of_type(self, params: dict[str, Any] | None = None) -> dict[str, Any]:
        return {"instances": list(self.instances.values())}

    def instances_get(self, params: dict[str, Any]) -> dict[str, Any]:
        return self.instances.get(str(params.get("id")), {})

    def instances_import(self, params: dict[str, Any]) -> dict[str, str]:
        instance_id = f"imported-{len(self.instances) + 1}"
        components = {
            name: {"path": path, "external": name in params.get("externalComponents", [])}
            for name, path in (params.get("componentPaths") or {}).items()
        }
        self.instances[instance_id] = {
            "id": instance_id,
            "name": params.get("name") or "",
            "type": params.get("type") or "",
            "path": params.get("path") or "",
            "running": False,
            "components": components,
        }
        return {"id": instance_id}

    def instance_configuration(self, instance_id: str) -> dict[str, Any]:
        return {"values": {}, "launchValues": {}, "valuesTruncated": False, "launchValuesTruncated": False}

    def credentials_get(self, account: str, key: str) -> str | None:
        return self.credentials.get((account, key))

    def credentials_set(self, account: str, key: str, value: str) -> None:
        self.credentials[(account, key)] = value

    def credentials_delete(self, account: str, key: str) -> None:
        self.credentials.pop((account, key), None)

    def process_run(self, params: dict[str, Any]) -> dict[str, str]:
        self.processes.append(params)
        return {"taskId": f"task-{len(self.tasks) + 1}"}

    def process_cancel(self, params: dict[str, Any]) -> None:
        self.processes.append({"cancel": params.get("taskId")})


def fixture(name: str) -> Any:
    with open(os.path.join(FIXTURES, name), encoding="utf-8") as handle:
        return json.load(handle)


def wait_for(predicate, timeout: float = 5.0, interval: float = 0.02) -> bool:
    deadline = time.time() + timeout
    while time.time() < deadline:
        if predicate():
            return True
        time.sleep(interval)
    return predicate()


def make_version_folder(root: str, name: str, data: dict[str, Any], *, isolation: bool = False) -> str:
    """A version folder with its JSON, as PCL lays it out."""
    core = os.path.join(root, "versions", name)
    os.makedirs(core, exist_ok=True)
    with open(os.path.join(core, name + ".json"), "w", encoding="utf-8") as handle:
        json.dump(data, handle)
    return core
