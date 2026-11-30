"""Checking the install parameters before an instance is created."""

from __future__ import annotations

from typing import Any

LOADER_TYPES = ("vanilla", "forge", "neoforge", "fabric", "optifine", "liteloader")


def validate_spec(container, values: dict[str, Any]) -> dict[str, str]:
    """What is wrong with these values, by parameter. An empty map means they are good."""
    issues: dict[str, str] = {}
    version = str(values.get("minecraftVersion") or "").strip()
    if not version:
        issues["minecraftVersion"] = container.text("issues.versionRequired")
    loader = str(values.get("loaderType") or "vanilla").strip()
    if loader not in LOADER_TYPES:
        issues["loaderType"] = container.text("issues.unknownLoader", loader=loader)
    if loader not in ("vanilla",):
        loader_version = str(values.get("loaderVersion") or "").strip()
        if loader in ("forge", "neoforge", "fabric", "liteloader") and not loader_version:
            issues["loaderVersion"] = container.text("issues.loaderVersionRequired")
        if loader == "optifine" and not str(values.get("optifineVersion") or "").strip():
            issues["optifineVersion"] = container.text("issues.optifineVersionRequired")
    isolation = values.get("isolation")
    if isolation is not None and not isinstance(isolation, bool):
        issues["isolation"] = container.text("issues.notBoolean")
    return issues
