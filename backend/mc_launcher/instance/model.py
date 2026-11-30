"""One Minecraft version folder, as the launcher sees it."""

from __future__ import annotations

import os
from dataclasses import dataclass, field
from typing import Any

from mc_launcher.instance.json_merge import VersionJson

STATE_NAMES = (
    "Error",
    "Original",
    "Snapshot",
    "Fool",
    "OptiFine",
    "Old",
    "Forge",
    "NeoForge",
    "LiteLoader",
    "Fabric",
)

CARD_TYPES = ("Auto", "Hidden", "API", "OriginalLike", "Rubbish", "Fool", "Error")


@dataclass
class MinecraftInstance:
    """A version folder: its name, its JSON and where the game runs."""

    instance_id: str
    root: str
    components: dict[str, dict[str, Any]] = field(default_factory=dict)
    _version_json: VersionJson | None = None

    @property
    def name(self) -> str:
        return os.path.basename(self.root.rstrip("\\/")) or self.root

    @property
    def core(self) -> str:
        return self.components.get("core", {}).get("path", self.root)

    @property
    def game_path(self) -> str:
        """The working directory: the version itself when isolated, else the shared root."""
        return self.components.get("game", {}).get("path", self.core)

    @property
    def java_dir(self) -> str:
        return self.components.get("java", {}).get("path", "")

    @property
    def version_json(self) -> VersionJson:
        if self._version_json is None:
            self._version_json = VersionJson.load(self.core, self.name)
        return self._version_json

    def invalidate(self) -> None:
        self._version_json = None

    def summary(self) -> dict[str, Any]:
        """What the overview and the launcher list show about this version."""
        try:
            version = self.version_json
            version_name = version.vanilla_name()
            loaders = version.loaders()
            state = version.state()
            release_time = version.release_time()
            valid = version.is_valid()
            error = ""
        except Exception as failure:  # noqa: BLE001 - a broken version is listed, not raised
            version_name, loaders, state, release_time, valid = "", {}, "Error", "", False
            error = f"{type(failure).__name__}: {failure}"
        return {
            "id": self.instance_id,
            "name": self.name,
            "root": self.root,
            "core": self.core,
            "game": self.game_path,
            "java": self.java_dir,
            "version": version_name,
            "loaders": loaders,
            "state": state,
            "releaseTime": release_time,
            "valid": valid,
            "error": error,
        }

    def card(self, settings) -> dict[str, Any]:
        """The version's card in the launcher list, with PCL's stored metadata."""
        summary = self.summary()
        summary.update(
            {
                "isStar": settings.instance_bool(self.instance_id, "IsStar"),
                "displayType": settings.instance_int(self.instance_id, "DisplayType"),
                "logo": settings.instance_str(self.instance_id, "Logo"),
                "customInfo": settings.instance_str(self.instance_id, "CustomInfo"),
                "modable": bool(summary.get("loaders")) or summary.get("state") != "Original",
            }
        )
        return summary


def instance_from_view(view: dict[str, Any]) -> MinecraftInstance:
    """Build the model from what the host answers about one instance."""
    components = view.get("components") or {}
    root = view.get("path") or ""
    return MinecraftInstance(
        instance_id=view.get("id") or "",
        root=root,
        components=components,
    )
