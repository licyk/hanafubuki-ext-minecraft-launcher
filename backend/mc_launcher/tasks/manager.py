"""The Task Center activities a download or a launch runs as."""

from __future__ import annotations

import threading
from typing import Any

from mc_launcher.errors import RpcError, UNAVAILABLE


class TaskManager:
    """Registers activities, reports their units, and cancels their workers."""

    def __init__(self, container) -> None:
        self.container = container
        self._lock = threading.RLock()
        self._cancel: dict[str, threading.Event] = {}
        self._titles: dict[str, str] = {}

    def begin(self, title: str, instance_id: str | None = None) -> tuple[str, threading.Event]:
        host = self.container.host
        try:
            task_id = host.tasks_begin(title, instance_id=instance_id)
            if isinstance(task_id, dict):
                task_id = task_id.get('taskId') or task_id.get('id')
        except RpcError as error:
            if error.code == UNAVAILABLE:
                return "", threading.Event()
            raise
        event = threading.Event()
        with self._lock:
            self._cancel[task_id] = event
            self._titles[task_id] = title
        return task_id, event

    def update(self, task_id: str, completed: int, total: int | None = None) -> None:
        if not task_id:
            return
        try:
            self.container.host.tasks_update(task_id, completed, total)
        except RpcError:
            return

    def finish(self, task_id: str, status: str = "completed", error: str | None = None) -> None:
        if not task_id:
            return
        with self._lock:
            self._cancel.pop(task_id, None)
            self._titles.pop(task_id, None)
        try:
            self.container.host.tasks_finish(task_id, status, error)
        except RpcError:
            return

    def cancel(self, task_id: str) -> None:
        with self._lock:
            event = self._cancel.get(task_id)
        if event is not None:
            event.set()

    def cancelled(self, task_id: str) -> bool:
        with self._lock:
            event = self._cancel.get(task_id)
        return event is not None and event.is_set()

    def progress(
        self,
        activity_id: str,
        title: str,
        completed: float,
        total: float | None,
        done: bool = False,
        error: str | None = None,
        instance_id: str | None = None,
    ) -> None:
        """Report a ``ui.progress`` bar the home dock and the instance panel show."""
        params: dict[str, Any] = {
            "id": activity_id,
            "title": title,
            "completed": completed,
            "done": done,
        }
        if total is not None:
            params["total"] = total
        if error:
            params["error"] = error
        if instance_id:
            params["instanceId"] = instance_id
            params["showOnManage"] = True
        try:
            self.container.host.ui_progress(params)
        except RpcError:
            return
