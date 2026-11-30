"""The mod loader lists, and the plan that installs one."""

from __future__ import annotations

from typing import Any

FORGE_PROMOS = "https://bmclapi2.bangbang93.com/forge/promos"
NEOFORGE_VERSIONS = "https://maven.neoforged.net/api/maven/versions/releases/net/neoforged/neoforge"
FABRIC_VERSIONS = "https://meta.fabricmc.net/v2/versions/loader/{mc}"
OPTIFINE_LIST = "https://bmclapi2.bangbang93.com/optifine/{mc}"


def versions_for(container, loader: str, minecraft_version: str) -> list[str]:
    """The loader's versions that apply to one Minecraft version, newest first."""
    if loader == "fabric":
        data = container.http.fetch_json(FABRIC_VERSIONS.format(mc=minecraft_version))
        return [str(entry.get("loader", {}).get("version")) for entry in data if isinstance(entry, dict)]
    if loader == "optifine":
        data = container.http.fetch_json(OPTIFINE_LIST.format(mc=minecraft_version))
        return [str(entry.get("patch")) for entry in data if isinstance(entry, dict)]
    if loader == "forge":
        data = container.http.fetch_json(f"https://bmclapi2.bangbang93.com/forge/minecraft/{minecraft_version}")
        return sorted(
            (str(entry.get("version")) for entry in data if isinstance(entry, dict)),
            reverse=True,
        )
    if loader == "neoforge":
        data = container.http.fetch_json(NEOFORGE_VERSIONS)
        versions = data.get("versions") if isinstance(data, dict) else None
        return [str(item) for item in (versions or []) if str(item).startswith(_neoforge_prefix(minecraft_version))]
    return []


def _neoforge_prefix(minecraft_version: str) -> str:
    parts = minecraft_version.split(".")
    if len(parts) >= 2 and parts[1] == "20" and len(parts) >= 3 and parts[2] == "1":
        return "1.20.1-"
    major = parts[1] if len(parts) > 1 else "21"
    return f"{major}."
