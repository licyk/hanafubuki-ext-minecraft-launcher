"""Reading a version's JSON, merging its parents, and naming what it is.

The naming rules follow Plain Craft Launcher's ``McVersion.GetVanillaName``
(``PCLCS/Minecraft/McVersion.cs``): the version number may only survive in a
dozen different places, and the order they are tried in decides what the card
says. See ``docs/04-pcl-launch-subsystem.md`` §1.1.
"""

from __future__ import annotations

import json
import os
import re
import zipfile
from typing import Any

from mc_launcher.mcversion import fools
from mc_launcher.mcversion.compare import compare, tokens

LOADER_KEYS = ("fabric", "quilt", "forge", "neoforge", "liteloader", "optifine")

_VERSION_IN_ID = re.compile(r"(\d+\.[\d.]+[\w.-]*)")


class VersionJson:
    """One version's JSON, with its ``inheritsFrom`` chain and HMCL patches merged."""

    def __init__(self, name: str, merged: dict[str, Any], raw: dict[str, Any]) -> None:
        self.name = name
        self.merged = merged
        self.raw = raw

    # ---- loading ---------------------------------------------------------

    @classmethod
    def load(cls, core: str, name: str) -> "VersionJson":
        """Read `<core>/<name>.json` (or the one JSON that looks like a version)."""
        path = _json_path(core, name)
        raw = _read_json(path)
        merged = _merge_chain(core, raw, set())
        return cls(name, merged, raw)

    # ---- what it is ------------------------------------------------------

    def is_valid(self) -> bool:
        """A version needs a main class and something that names its version."""
        return bool(self.merged.get("mainClass")) and bool(self.vanilla_name())

    def vanilla_name(self) -> str:
        """The Minecraft version this JSON belongs to, by PCL's priority chain."""
        merged = self.merged

        release_year = _release_year(merged.get("releaseTime"))
        if release_year and 2000 < release_year < 2013:
            return "Old"
        if str(merged.get("type") or "").lower() == "pending":
            return "pending"
        for key in ("clientVersion", "client_version"):
            value = merged.get(key)
            if isinstance(value, str) and value.strip():
                return value.strip()
        patches = merged.get("patches")
        if isinstance(patches, list):
            for patch in patches:
                if isinstance(patch, dict) and patch.get("id") == "game":
                    value = patch.get("version")
                    if isinstance(value, str) and value.strip():
                        return value.strip()
        fml = _argument_value(merged, "--fml.mcVersion")
        if fml:
            return fml
        inherited = merged.get("inheritsFrom")
        jar = merged.get("jar")
        if isinstance(inherited, str) and inherited.strip():
            return (jar if isinstance(jar, str) and jar.strip() else inherited).strip()
        from_downloads = _from_downloads(merged)
        if from_downloads:
            return from_downloads
        from_libraries = _from_libraries(merged)
        if from_libraries:
            return from_libraries
        if isinstance(jar, str) and jar.strip() and _looks_like_version(jar):
            return jar.strip()
        identity = merged.get("id")
        if isinstance(identity, str):
            match = _VERSION_IN_ID.search(identity)
            if match:
                return match.group(1)
        return _fallback_version(merged)

    def loaders(self) -> dict[str, str]:
        """Which mod loaders this version carries, and their versions."""
        found: dict[str, str] = {}
        libraries = self.merged.get("libraries")
        if isinstance(libraries, list):
            for entry in libraries:
                name = _library_name(entry)
                if not name:
                    continue
                lowered = name.lower()
                version = name.rsplit(":", 1)[-1] if ":" in name else ""
                if "net.fabricmc:fabric-loader" in lowered:
                    found.setdefault("fabric", version)
                elif "org.quiltmc:quilt-loader" in lowered:
                    found.setdefault("quilt", version)
                elif "net.minecraftforge:forge" in lowered or "net.minecraftforge:fmlloader" in lowered:
                    found.setdefault("forge", version)
                elif "net.neoforged" in lowered and "neoforge" in lowered:
                    found.setdefault("neoforge", version)
                elif "com.mumfrey:liteloader" in lowered:
                    found.setdefault("liteloader", version)
                elif "optifine:optifine" in lowered or "optifine:launchwrapper-of" in lowered:
                    found.setdefault("optifine", version)
        if str(self.merged.get("mainClass") or "").lower().startswith("net.fabricmc"):
            found.setdefault("fabric", "")
        if str(self.merged.get("mainClass") or "").lower().startswith("cpw.mods"):
            found.setdefault("forge", "")
        return found

    def state(self) -> str:
        """PCL's one-word state: the loader that wins, or what kind of version it is."""
        loaders = self.loaders()
        for key in ("fabric", "quilt", "forge", "neoforge", "liteloader", "optifine"):
            if key in loaders:
                return {
                    "fabric": "Fabric",
                    "quilt": "Fabric",
                    "forge": "Forge",
                    "neoforge": "NeoForge",
                    "liteloader": "LiteLoader",
                    "optifine": "OptiFine",
                }[key]
        version = self.vanilla_name()
        if version in ("", "pending") and not self.merged.get("mainClass"):
            return "Error"
        if version == "Old":
            return "Old"
        if fools.is_fool(version):
            return "Fool"
        kind = str(self.merged.get("type") or "").lower()
        if kind in ("snapshot", "pending") or _is_snapshot(version):
            return "Snapshot"
        return "Original"

    def release_time(self) -> str:
        value = self.merged.get("releaseTime") or self.merged.get("time") or ""
        return value if isinstance(value, str) else ""

    def main_class(self) -> str:
        value = self.merged.get("mainClass")
        return value if isinstance(value, str) else ""

    def drop(self) -> int:
        """PCL's comparable drop number, e.g. `1.21.5` -> 210."""
        parts = tokens(self.vanilla_name())
        if not parts:
            return 209
        if parts[0] == 1 and len(parts) >= 2:
            return 200 + parts[1]
        if parts[0] >= 26 and len(parts) >= 2:
            return parts[0] * 10 + parts[1]
        return 209

    def sort_key(self) -> tuple:
        """Newest first, then by loader presence, then by name."""
        loaders = self.loaders()
        return (
            _negated_time(self.release_time()),
            -sum(1 for key in ("fabric", "neoforge", "forge", "optifine", "liteloader") if key in loaders),
            self.vanilla_name(),
        )


# ---- helpers -------------------------------------------------------------


def _json_path(core: str, name: str) -> str:
    preferred = os.path.join(core, name + ".json")
    if os.path.isfile(preferred):
        return preferred
    try:
        for entry in sorted(os.listdir(core)):
            if not entry.lower().endswith(".json"):
                continue
            path = os.path.join(core, entry)
            try:
                data = _read_json(path)
            except (OSError, ValueError):
                continue
            if isinstance(data, dict) and ("mainClass" in data or "inheritsFrom" in data):
                return path
    except OSError:
        pass
    raise FileNotFoundError(name + ".json")


def _read_json(path: str) -> dict[str, Any]:
    with open(path, encoding="utf-8-sig") as handle:
        data = json.load(handle)
    if not isinstance(data, dict):
        raise ValueError("a version JSON is an object")
    return data


def _merge_chain(core: str, raw: dict[str, Any], seen: set[str]) -> dict[str, Any]:
    """Merge this JSON with its parents: the child's libraries come first."""
    data = json.loads(json.dumps(raw))
    patches = data.get("patches")
    if isinstance(patches, list) and patches:
        data = _apply_patches(data, patches)
    parent = data.get("inheritsFrom") or _legacy_inherit(data)
    if not isinstance(parent, str) or not parent.strip() or parent in seen:
        return data
    seen.add(parent)
    try:
        parent_raw = _read_json(_json_path(core, parent))
    except (OSError, ValueError):
        return data
    merged_parent = _merge_chain(core, parent_raw, seen)
    return _merge_two(data, merged_parent)


def _apply_patches(data: dict[str, Any], patches: list[Any]) -> dict[str, Any]:
    """HMCL writes a version as a list of patches; each one overrides the last."""
    game_version = ""
    for patch in patches:
        if isinstance(patch, dict) and patch.get("id") == "game":
            value = patch.get("version")
            if isinstance(value, str) and value.strip():
                game_version = value.strip()
    result: dict[str, Any] = {key: value for key, value in data.items() if key != "patches"}
    ordered = sorted(
        (patch for patch in patches if isinstance(patch, dict)),
        key=lambda patch: patch.get("priority", 0),
    )
    for patch in ordered:
        result = _merge_two(json.loads(json.dumps(patch)), result)
    result.pop("patches", None)
    result["id"] = data.get("id") or result.get("id")
    if game_version:
        result["clientVersion"] = game_version
    result.pop("inheritsFrom", None)
    return result


def _merge_two(child: dict[str, Any], parent: dict[str, Any]) -> dict[str, Any]:
    merged = {key: value for key, value in parent.items()}
    for key, value in child.items():
        if key == "libraries" and isinstance(value, list):
            parent_libraries = parent.get("libraries")
            merged["libraries"] = list(value) + (
                list(parent_libraries) if isinstance(parent_libraries, list) else []
            )
        elif key == "arguments" and isinstance(value, dict):
            arguments: dict[str, Any] = {}
            for section in ("game", "jvm"):
                collected: list[Any] = []
                parent_section = (parent.get("arguments") or {}).get(section)
                if isinstance(parent_section, list):
                    collected.extend(parent_section)
                child_section = value.get(section)
                if isinstance(child_section, list):
                    collected.extend(child_section)
                if collected:
                    arguments[section] = collected
            inherited = {k: v for k, v in (parent.get("arguments") or {}).items() if k not in arguments}
            merged["arguments"] = {**inherited, **arguments}
        else:
            merged[key] = value
    return merged


def _legacy_inherit(data: dict[str, Any]) -> str:
    """Old LiteLoader versions name their parent with `jar` and no `inheritsFrom`."""
    if "liteloader" in str(data.get("id") or "").lower():
        jar = data.get("jar")
        if isinstance(jar, str) and jar.strip():
            return jar.strip()
    return ""


def _release_year(value: Any) -> int:
    if not isinstance(value, str) or len(value) < 4:
        return 0
    try:
        return int(value[:4])
    except ValueError:
        return 0


def _argument_value(data: dict[str, Any], flag: str) -> str:
    arguments = data.get("arguments")
    game = arguments.get("game") if isinstance(arguments, dict) else None
    if not isinstance(game, list):
        return ""
    for index, entry in enumerate(game):
        if entry == flag and index + 1 < len(game) and isinstance(game[index + 1], str):
            return game[index + 1].strip()
        if isinstance(entry, dict) and entry.get("value") == flag:
            values = entry.get("value")
            if isinstance(values, list) and len(values) > 1:
                return str(values[1]).strip()
    return ""


def _from_downloads(data: dict[str, Any]) -> str:
    downloads = data.get("downloads")
    if not isinstance(downloads, dict):
        return ""
    for entry in downloads.values():
        if not isinstance(entry, dict):
            continue
        url = entry.get("url")
        if isinstance(url, str) and "/mc/game/" in url:
            tail = url.split("/mc/game/", 1)[1]
            piece = tail.split("/", 2)
            if len(piece) >= 2 and piece[1]:
                return piece[1]
    return ""


def _from_libraries(data: dict[str, Any]) -> str:
    libraries = data.get("libraries")
    if not isinstance(libraries, list):
        return ""
    for entry in libraries:
        name = _library_name(entry)
        if not name:
            continue
        lowered = name.lower()
        if any(marker in lowered for marker in ("net.fabricmc:intermediary", "org.quiltmc:hashed")):
            parts = name.split(":")
            if len(parts) >= 3 and _looks_like_version(parts[2]):
                return parts[2]
    return ""


def _library_name(entry: Any) -> str:
    if not isinstance(entry, dict):
        return ""
    name = entry.get("name")
    return name if isinstance(name, str) else ""


def _fallback_version(data: dict[str, Any]) -> str:
    """Last resort: a version number anywhere in the text without its libraries."""
    stripped = {key: value for key, value in data.items() if key != "libraries"}
    text = json.dumps(stripped, ensure_ascii=False)
    match = _VERSION_IN_ID.search(text)
    return match.group(1) if match else ""


def _looks_like_version(text: str) -> bool:
    return bool(re.fullmatch(r"\d+\.[\d.\w-]+", text or ""))


def _is_snapshot(version: str) -> bool:
    lowered = (version or "").lower()
    return bool(re.fullmatch(r"\d{2}w\d{2}[a-z]", lowered)) or "pre" in lowered or "rc" in lowered


def _negated_time(release_time: str) -> float:
    """Sort newest first: turn an ISO time into a negative seconds value."""
    text = (release_time or "").replace("Z", "")
    try:
        from datetime import datetime

        parsed = datetime.fromisoformat(text)
    except (TypeError, ValueError):
        return 0.0
    return -parsed.timestamp()


def read_jar_version(core: str, name: str) -> dict[str, Any] | None:
    """Read `version.json` from `<core>/<name>.jar`, when the client jar has one."""
    path = os.path.join(core, name + ".jar")
    if not os.path.isfile(path):
        return None
    try:
        with zipfile.ZipFile(path) as archive:
            try:
                with archive.open("version.json") as handle:
                    data = json.loads(handle.read().decode("utf-8-sig"))
            except KeyError:
                return None
    except (OSError, ValueError, zipfile.BadZipFile):
        return None
    return data if isinstance(data, dict) else None


def compare_versions(left: str, right: str) -> int:
    return compare(left, right)
