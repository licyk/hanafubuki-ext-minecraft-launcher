"""The launcher's settings: one JSON file for the app, one per instance."""

from __future__ import annotations

import json
import os
import threading
from typing import Any, Callable

from mc_launcher.settings.defaults import GLOBAL, INSTANCE, coerce


class SettingsStore:
    """Reads and writes the launcher's settings, and notifies their listeners."""

    def __init__(self, container) -> None:
        self.container = container
        self._lock = threading.RLock()
        self._global: dict[str, Any] = {}
        self._instances: dict[str, dict[str, Any]] = {}
        self._listeners: list[Callable[[str | None], None]] = []
        self._loaded = False

    # ---- lifecycle -------------------------------------------------------

    def activate(self) -> None:
        with self._lock:
            self._global = self._read(self._global_path(), GLOBAL)
            self._loaded = True

    def on_settings_event(self, data: dict[str, Any]) -> None:
        """A host settings event only tells the launcher to re-read what changed."""
        values = (data or {}).get("values")
        if isinstance(values, dict):
            self._notify(None)

    def subscribe(self, listener: Callable[[str | None], None]) -> None:
        self._listeners.append(listener)

    def _notify(self, instance_id: str | None) -> None:
        for listener in list(self._listeners):
            try:
                listener(instance_id)
            except Exception:  # noqa: BLE001 - a listener must not break a write
                continue

    # ---- global ----------------------------------------------------------

    def get(self, key: str, default: Any = None) -> Any:
        with self._lock:
            if key in self._global:
                return self._global[key]
            entry = GLOBAL.get(key)
            return entry[0] if entry else default

    def get_int(self, key: str) -> int:
        value = self.get(key)
        return value if isinstance(value, int) and not isinstance(value, bool) else 0

    def get_bool(self, key: str) -> bool:
        return bool(self.get(key))

    def get_str(self, key: str) -> str:
        value = self.get(key)
        return value if isinstance(value, str) else ""

    def set(self, key: str, value: Any) -> None:
        entry = GLOBAL.get(key)
        if entry is None:
            raise KeyError(key)
        kind = entry[1]
        coerced = coerce(kind, value)
        if coerced is None:
            raise ValueError(f"`{key}` does not take {value!r}")
        with self._lock:
            if self._global.get(key) == coerced:
                return
            self._global[key] = coerced
            self._write(self._global_path(), self._global)
        self._notify(None)

    def patch(self, values: dict[str, Any], instance_id: str | None = None) -> dict[str, Any]:
        """Apply a patch; ``None`` resets a key to its default."""
        table = INSTANCE if instance_id else GLOBAL
        target = self.instance(instance_id) if instance_id else self._global
        changed = False
        with self._lock:
            for key, value in values.items():
                entry = table.get(key)
                if entry is None:
                    raise KeyError(key)
                if value is None:
                    if key in target:
                        del target[key]
                        changed = True
                    continue
                coerced = coerce(entry[1], value)
                if coerced is None:
                    raise ValueError(f"`{key}` does not take {value!r}")
                if target.get(key) != coerced:
                    target[key] = coerced
                    changed = True
            if changed:
                self._write(self._path(instance_id), target)
        if changed:
            self._notify(instance_id)
        return self.values(instance_id)

    def reset(self, keys: list[str], instance_id: str | None = None) -> None:
        self.patch({key: None for key in keys}, instance_id)

    def values(self, instance_id: str | None = None) -> dict[str, Any]:
        """Every declared value, defaults filled in."""
        table = INSTANCE if instance_id else GLOBAL
        stored = self.instance(instance_id) if instance_id else self._global
        with self._lock:
            return {key: stored.get(key, entry[0]) for key, entry in table.items()}

    def declared(self, instance_id: str | None = None) -> dict[str, Any]:
        """The declared keys with their kinds, for the settings page."""
        table = INSTANCE if instance_id else GLOBAL
        return {key: {"kind": entry[1], "default": entry[0]} for key, entry in table.items()}

    # ---- per instance ----------------------------------------------------

    def instance(self, instance_id: str) -> dict[str, Any]:
        with self._lock:
            if instance_id not in self._instances:
                self._instances[instance_id] = self._read(self._path(instance_id), INSTANCE)
            return self._instances[instance_id]

    def instance_value(self, instance_id: str, key: str, default: Any = None) -> Any:
        stored = self.instance(instance_id)
        if key in stored:
            return stored[key]
        entry = INSTANCE.get(key)
        return entry[0] if entry else default

    def instance_bool(self, instance_id: str, key: str) -> bool:
        return bool(self.instance_value(instance_id, key))

    def instance_int(self, instance_id: str, key: str) -> int:
        value = self.instance_value(instance_id, key)
        return value if isinstance(value, int) and not isinstance(value, bool) else 0

    def instance_str(self, instance_id: str, key: str) -> str:
        value = self.instance_value(instance_id, key)
        return value if isinstance(value, str) else ""

    def forget_instance(self, instance_id: str) -> None:
        with self._lock:
            self._instances.pop(instance_id, None)

    # ---- files -----------------------------------------------------------

    def _global_path(self) -> str:
        return os.path.join(self.container.data_dir, "settings.json")

    def _path(self, instance_id: str | None) -> str:
        if not instance_id:
            return self._global_path()
        return os.path.join(self.container.data_dir, "instances", f"{_safe(instance_id)}.json")

    def _read(self, path: str, table: dict[str, tuple[Any, str]]) -> dict[str, Any]:
        try:
            with open(path, encoding="utf-8") as handle:
                raw = json.load(handle)
        except (OSError, ValueError):
            return {}
        if not isinstance(raw, dict):
            return {}
        result: dict[str, Any] = {}
        for key, value in raw.items():
            entry = table.get(key)
            if entry is None:
                continue
            coerced = coerce(entry[1], value)
            if coerced is not None:
                result[key] = coerced
        return result

    def _write(self, path: str, values: dict[str, Any]) -> None:
        directory = os.path.dirname(path)
        if directory:
            os.makedirs(directory, exist_ok=True)
        temp = path + ".tmp"
        with open(temp, "w", encoding="utf-8") as handle:
            json.dump(values, handle, ensure_ascii=False, indent=2, sort_keys=True)
            handle.write("\n")
        os.replace(temp, path)


def _safe(name: str) -> str:
    return "".join(ch if ch.isalnum() or ch in "-_" else "_" for ch in name)
