"""Starting the game as one Task Center activity and watching its output."""

from __future__ import annotations

import os
import threading
from typing import Any

from hanafubuki_extension import RpcError


class LaunchRunner:
    """One launch at a time: the running process, its output tail and its stage."""

    def __init__(self, container) -> None:
        self.container = container
        self._lock = threading.RLock()
        self._task_id = ""
        self._instance_id = ""
        self._stage = ""
        self._running = False
        self._log: list[str] = []
        self._plan: dict[str, Any] = {}

    # ---- state -----------------------------------------------------------

    def snapshot(self) -> dict[str, Any]:
        with self._lock:
            return {
                "running": self._running,
                "instanceId": self._instance_id,
                "taskId": self._task_id,
                "stage": self._stage,
                "logTail": self._log[-200:],
            }

    def on_output(self, params: dict[str, Any]) -> None:
        if params.get("taskId") != self._task_id:
            return
        data = params.get("data")
        if not isinstance(data, str):
            return
        with self._lock:
            self._log.extend(data.splitlines())
            if len(self._log) > 2000:
                del self._log[: len(self._log) - 1000]
        self._update_stage(data)

    def on_exit(self, params: dict[str, Any]) -> None:
        if params.get("taskId") != self._task_id:
            return
        with self._lock:
            self._running = False
            self._stage = "ended"
        status = params.get("status") or "exited"
        code = params.get("exitCode")
        if status == "exited" and code in (0, None):
            self.container.events.notify(self.container.text("notices.gameEnded"))
        else:
            self.container.events.notify(
                self.container.text("notices.gameFailed", code=code), "error"
            )
        self.container.tasks.finish(self._task_id, "completed" if status == "exited" else "failed",
                                     params.get("error"))
        self._analyze_crash()
        self.container.events.poke()

    def stop(self) -> None:
        with self._lock:
            task_id = self._task_id
        if task_id:
            try:
                self.container.host.process_cancel({"taskId": task_id})
            except RpcError:
                return

    # ---- starting --------------------------------------------------------

    def start(self, instance_id: str = "") -> dict[str, Any]:
        from mc_launcher.instance import registry
        from mc_launcher.launch.command import build_command

        container = self.container
        with self._lock:
            if self._running:
                raise RpcError(-32003, container.text("errors.alreadyLaunching"))
        target = instance_id or self._default_instance()
        if not target:
            raise RpcError(-32003, container.text("errors.noVersionSelected"))
        model = registry.find(container, target)
        if model is None:
            raise RpcError(-32003, container.text("errors.unknownInstance"))
        plan = build_command(container, model)
        task_id, cancel = container.tasks.begin(
            container.text("tasks.launch", name=model.name), instance_id=target
        )
        with self._lock:
            self._task_id = task_id
            self._instance_id = target
            self._stage = "starting"
            self._running = True
            self._log = []
            self._plan = plan
        try:
            container.host.process_run(
                {
                    "argv": plan["argv"],
                    "cwd": plan["cwd"],
                    "env": plan.get("env") or {},
                    "instanceId": target,
                }
            )
        except RpcError as error:
            with self._lock:
                self._running = False
                self._stage = "failed"
            container.tasks.finish(task_id, "failed", error.message)
            raise
        container.events.poke()
        return {"taskId": task_id, "instanceId": target}

    def _default_instance(self) -> str:
        from mc_launcher.instance import registry

        instances = registry.list_all(self.container)
        return instances[0].instance_id if instances else ""

    # ---- watching --------------------------------------------------------

    def _update_stage(self, data: str) -> None:
        stages = (
            ("Setting user:", "user"),
            ("LWJGL Version", "lwjgl"),
            ("OpenAL initialized", "sound"),
            ("Created:", "textures"),
        )
        for marker, stage in stages:
            if marker in data:
                with self._lock:
                    if self._stage != stage:
                        self._stage = stage
                self.container.events.poke()

    def _analyze_crash(self) -> None:
        if not self._instance_id:
            return
        from mc_launcher.launch import crash

        try:
            crash.report_crash(self.container, self._instance_id, list(self._log))
        except Exception:  # noqa: BLE001 - a failed analysis is not a launch fault
            return


RUNNER: LaunchRunner | None = None


def runner_for(container) -> LaunchRunner:
    global RUNNER
    if RUNNER is None or RUNNER.container is not container:
        RUNNER = LaunchRunner(container)
    return RUNNER


def start(container, instance_id: str = "") -> dict[str, Any]:
    return runner_for(container).start(instance_id)


def stop(container) -> None:
    runner_for(container).stop()
