"""The `.minecraft` folders the launcher knows, and the versions inside them."""

from __future__ import annotations

import os
from typing import Any

from mc_launcher.errors import RpcError

FOLDER_SEPARATOR = ">"


class FolderList:
    """The user's Minecraft folders (PCL's `LaunchFolders`), and the selected one."""

    def __init__(self, container) -> None:
        self.container = container

    # ---- stored list -----------------------------------------------------

    def _parse(self) -> list[dict[str, str]]:
        raw = self.container.settings.get_str("LaunchFolders")
        folders: list[dict[str, str]] = []
        for entry in raw.split("|"):
            entry = entry.strip()
            if not entry:
                continue
            if FOLDER_SEPARATOR in entry:
                name, path = entry.split(FOLDER_SEPARATOR, 1)
            else:
                path, name = entry, ""
            path = path.strip()
            if not path:
                continue
            folders.append({"name": name.strip() or os.path.basename(path.rstrip("\\/")) or path, "path": path})
        return folders

    def _store(self, folders: list[dict[str, str]]) -> None:
        raw = "|".join(f"{folder['name']}{FOLDER_SEPARATOR}{folder['path']}" for folder in folders)
        self.container.settings.set("LaunchFolders", raw)

    # ---- reading ---------------------------------------------------------

    def snapshot(self) -> dict[str, Any]:
        folders = self._parse()
        selected = self.container.settings.get_str("LaunchFolderSelect")
        if not folders and self.container.instances_dir:
            folders = self._discover()
            if folders:
                self._store(folders)
        if not selected or not any(folder["path"] == selected for folder in folders):
            selected = folders[0]["path"] if folders else ""
            if selected:
                self.container.settings.set("LaunchFolderSelect", selected)
        return {"list": folders, "selected": selected}

    def current(self) -> str:
        return self.snapshot()["selected"]

    def _discover(self) -> list[dict[str, str]]:
        """PCL scans its own folder and `~/.minecraft`; start from the host's folder."""
        candidates: list[str] = []
        if self.container.instances_dir:
            candidates.append(self.container.instances_dir)
        # External Minecraft roots are added explicitly by the user; no automatic scan.
        found: list[dict[str, str]] = []
        for path in candidates:
            if os.path.isdir(path) and path not in [folder["path"] for folder in found]:
                found.append({"name": os.path.basename(path.rstrip("\\/")) or path, "path": path})
        return found

    # ---- editing ---------------------------------------------------------

    def add(self, path: str) -> dict[str, Any]:
        path = os.path.abspath(path)
        folders = self._parse()
        for folder in folders:
            if os.path.normcase(folder["path"]) == os.path.normcase(path):
                return {"list": folders, "selected": folder["path"], "added": False}
        if not os.path.isdir(path):
            raise RpcError(-32003, f"`{path}` is not a folder")
        folders.append({"name": os.path.basename(path.rstrip("\\/")) or path, "path": path})
        self._store(folders)
        self.container.settings.set("LaunchFolderSelect", path)
        return {"list": folders, "selected": path, "added": True}

    def select(self, path: str) -> dict[str, Any]:
        folders = self._parse()
        if not any(os.path.normcase(folder["path"]) == os.path.normcase(path) for folder in folders):
            raise RpcError(-32003, f"`{path}` is not a listed folder")
        self.container.settings.set("LaunchFolderSelect", path)
        return {"list": folders, "selected": path}

    def remove(self, path: str) -> dict[str, Any]:
        folders = [folder for folder in self._parse() if os.path.normcase(folder["path"]) != os.path.normcase(path)]
        self._store(folders)
        selected = self.container.settings.get_str("LaunchFolderSelect")
        if os.path.normcase(selected) == os.path.normcase(path):
            selected = folders[0]["path"] if folders else ""
            self.container.settings.set("LaunchFolderSelect", selected)
        return {"list": folders, "selected": selected}

    # ---- versions --------------------------------------------------------

    def versions(self) -> list[dict[str, Any]]:
        """The version folders of the selected Minecraft root."""
        root = self.current()
        if not root:
            return []
        versions_dir = os.path.join(root, "versions")
        if not os.path.isdir(versions_dir):
            return []
        entries: list[dict[str, Any]] = []
        try:
            names = sorted(os.listdir(versions_dir), key=str.lower)
        except OSError:
            return []
        for name in names:
            path = os.path.join(versions_dir, name)
            if not os.path.isdir(path):
                continue
            if not _has_version_json(path, name):
                continue
            try:
                mtime = int(os.path.getmtime(path))
            except OSError:
                mtime = 0
            entries.append({"name": name, "path": path, "mtime": mtime})
        return entries


def _has_version_json(path: str, name: str) -> bool:
    if os.path.isfile(os.path.join(path, name + ".json")):
        return True
    try:
        for entry in os.listdir(path):
            if entry.lower().endswith(".json"):
                return True
    except OSError:
        return False
    return False
