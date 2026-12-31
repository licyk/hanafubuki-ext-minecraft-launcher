"""Starting the game as one Task Center activity and watching its output."""

from __future__ import annotations

import os
import subprocess
import threading
from typing import Any

from mc_launcher.errors import RpcError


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
        self._process: subprocess.Popen | None = None
        self._watcher: threading.Thread | None = None
        self._secrets: list[str] = []
        self._stopping = False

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
            for secret in self._secrets:
                if secret:
                    data = data.replace(secret, "[redacted]")
            self._log.extend(data.splitlines())
            if len(self._log) > 2000:
                del self._log[: len(self._log) - 1000]
        self._update_stage(data)
        # Every line invalidates the bounded live tail, not only stage markers.
        self.container.events.poke()

    def on_exit(self, params: dict[str, Any]) -> None:
        if params.get("taskId") != self._task_id:
            return
        with self._lock:
            self._running = False
            self._stage = "ended"
        status = params.get("status") or "exited"
        code = params.get("exitCode")
        if status == "cancelled":
            self.container.events.notify(self.container.text("notices.stopping"))
        elif status == "exited" and code in (0, None):
            self.container.events.notify(self.container.text("notices.gameEnded"))
        else:
            self.container.events.notify(
                self.container.text("notices.gameFailed", code=code), "error"
            )
        self.container.tasks.finish(self._task_id, "cancelled" if status == "cancelled" else "completed" if status == "exited" and code in (0, None) else "failed",
                                     params.get("error"))
        if status != "cancelled" and code not in (0, None):
            self._analyze_crash()
        self.container.events.poke()

    def stop(self) -> None:
        with self._lock:
            process, watcher = self._process, self._watcher
            self._stopping = True
        if process and process.poll() is None:
            process.terminate()
            try:
                process.wait(timeout=5)
            except subprocess.TimeoutExpired:
                process.kill()
                process.wait(timeout=5)
        if watcher and watcher is not threading.current_thread():
            watcher.join(timeout=5)

    def _watch_process(self, process, task_id) -> None:
        try:
            if process.stdout:
                for line in process.stdout:
                    self.on_output({"taskId": task_id, "data": line})
            code = process.wait()
            status = "cancelled" if self._stopping else "exited"
            self.on_exit({"taskId": task_id, "status": status, "exitCode": code})
        finally:
            if process.stdout:
                process.stdout.close()
            with self._lock:
                if self._process is process:
                    self._process = None
                    self._secrets.clear()

    # ---- starting --------------------------------------------------------

    def start(self, instance_id: str = "") -> dict[str, Any]:
        from mc_launcher.instance import registry
        from mc_launcher.launch.command import build_command

        container = self.container
        with self._lock:
            if self._running or self._process is not None:
                raise RpcError(-32003, container.text("errors.alreadyLaunching"))
            self._running = True
            self._stopping = False
        task_id = ""
        try:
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
                if self._stopping:
                    raise RpcError(-32003, "Launch cancelled")
                self._task_id = task_id
                self._instance_id = target
                self._stage = "starting"
                self._log = []
                account = container.accounts.current() if container.accounts else None
                self._secrets = [(account or {}).get("accessToken") or ""]
                # Consume the command exactly once without printing argv or access tokens.
                env = {**os.environ, **(plan.get("env") or {})}
                for key in list(env):
                    if key in {"_JAVA_OPTIONS", "JAVA_TOOL_OPTIONS", "JDK_JAVA_OPTIONS", "CLASSPATH"} or key.startswith("HANAFUBUKI_"):
                        env.pop(key, None)
                process = subprocess.Popen(
                    plan["argv"], cwd=plan["cwd"], env=env, stdin=subprocess.DEVNULL,
                    stdout=subprocess.PIPE, stderr=subprocess.STDOUT, encoding="utf-8",
                    errors="replace", shell=False,
                    creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
                )
                self._process = process
                self._watcher = threading.Thread(target=self._watch_process, args=(process, task_id),
                                                name="minecraft-output", daemon=True)
                self._watcher.start()
            container.events.poke()
            return {"taskId": task_id, "instanceId": target}
        except Exception as error:
            with self._lock:
                self._running = False
                self._stage = "failed"
                self._secrets.clear()
            if task_id:
                container.tasks.finish(task_id, "failed", "Launch failed")
            if isinstance(error, RpcError):
                raise
            raise RpcError(-32003, "Minecraft process launch failed") from error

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
