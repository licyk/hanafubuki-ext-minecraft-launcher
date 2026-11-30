"""Pushed state: one whole snapshot, coalesced to at most four pushes a second."""

from __future__ import annotations

import threading
from typing import Any, Callable

from hanafubuki_extension import RpcError

PUSH_INTERVAL_SECONDS = 0.25


class EventPublisher:
    """Publishes ``ui.emit`` states and per-frame events."""

    def __init__(self, container) -> None:
        self.container = container
        self._lock = threading.Lock()
        self._timer: threading.Timer | None = None
        self._pending = False
        self._state: Callable[[], Any] | None = None

    def bind(self, build_state: Callable[[], Any]) -> None:
        self._state = build_state

    def poke(self) -> None:
        with self._lock:
            if self._timer is not None:
                self._pending = True
                return
            self._timer = threading.Timer(PUSH_INTERVAL_SECONDS, self._flush)
            self._timer.daemon = True
            self._timer.start()

    def _flush(self) -> None:
        with self._lock:
            self._timer = None
            pending = self._pending
            self._pending = False
        self.publish()
        if pending:
            self.poke()

    def publish(self) -> None:
        if self._state is None:
            return
        try:
            state = self._state()
        except Exception:  # noqa: BLE001 - a broken snapshot is not a fault
            return
        try:
            self.container.host.emit_state(state)
        except RpcError:
            return

    def emit_frame(
        self, frame: str, event: str, payload: Any = None, instance_id: str | None = None
    ) -> None:
        try:
            self.container.host.emit_frame(frame, event, payload, instance_id=instance_id)
        except RpcError:
            return

    def notify(self, message: str, level: str = "info") -> None:
        try:
            self.container.host.ui_notify({"message": message, "level": level})
        except RpcError:
            return

    def stop(self) -> None:
        with self._lock:
            if self._timer is not None:
                self._timer.cancel()
                self._timer = None
