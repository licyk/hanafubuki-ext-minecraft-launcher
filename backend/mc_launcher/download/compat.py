"""Which components a version may combine, as PCL's install page decides."""

from __future__ import annotations

from mc_launcher.mcversion.compare import compare, tokens


def optifine_problem(minecraft: str, loader: str, loader_version: str) -> str:
    """Why OptiFine cannot join this combination, or an empty string."""
    if loader == "neoforge":
        return "optifineNeoForge"
    if loader == "forge" and _in_range(minecraft, "1.13", "1.14.3"):
        return "optifineForge113"
    if loader == "fabric" and _at_least(minecraft, "1.20.5"):
        return "optifineFabric1205"
    return ""


def fabric_api_problem(minecraft: str, fabric_version: str) -> str:
    """Fabric API tracks the loader, so a very new API needs a new loader."""
    if not fabric_version:
        return ""
    if _at_least(minecraft, "1.20.5") and compare(fabric_version, "0.100.0") < 0:
        return "fabricApiOld"
    return ""


def optifabric_problem(minecraft: str, fabric_version: str) -> str:
    if _at_least(minecraft, "1.20.5"):
        return "optifabricNew"
    return ""


def loader_supports(minecraft: str, loader: str) -> bool:
    """Whether a loader has builds for this Minecraft version at all."""
    if loader == "liteloader":
        return compare(minecraft, "1.12.2") <= 0
    if loader == "neoforge":
        return _at_least(minecraft, "1.20.1")
    if loader == "forge":
        return _at_least(minecraft, "1.1")
    return True


def _at_least(version: str, other: str) -> bool:
    return compare(version, other) >= 0


def _in_range(version: str, low: str, high: str) -> bool:
    return compare(version, low) >= 0 and compare(version, high) <= 0


def drop(version: str) -> int:
    """PCL's drop number for a Minecraft version."""
    parts = tokens(version)
    if not parts:
        return 209
    if parts[0] == 1 and len(parts) >= 2:
        return 200 + parts[1]
    return 209
