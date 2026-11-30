"""Installing a mod loader: the files it needs and the JSON it writes."""

from __future__ import annotations

import json
import os
from typing import Any

from hanafubuki_extension import REQUEST_FAILED, RpcError

FABRIC_PROFILE = "https://meta.fabricmc.net/v2/versions/loader/{mc}/{loader}/profile/json"
FORGE_INSTALLER = (
    "https://bmclapi2.bangbang93.com/maven/net/minecraftforge/forge/"
    "{mc}-{forge}/forge-{mc}-{forge}-installer.jar"
)
NEOFORGE_INSTALLER = (
    "https://maven.neoforged.net/releases/net/neoforged/neoforge/"
    "{version}/neoforge-{version}-installer.jar"
)
OPTIFINE_INSTALLER = "https://bmclapi2.bangbang93.com/optifine/{mc}/HD_U/{patch}"


def plan(container, model, loader: str, loader_version: str, values: dict[str, Any]) -> dict[str, Any]:
    """What installing this loader means: a profile or an installer, and a JSON."""
    if loader == "fabric":
        return _fabric(container, model, loader_version)
    if loader in ("forge", "neoforge"):
        return _forgelike(container, model, loader, loader_version)
    if loader == "optifine":
        return _optifine(container, model, loader_version, values)
    if loader == "liteloader":
        return {
            "kind": "liteloader",
            "notice": container.text("notices.liteloaderManual"),
            "downloads": [],
        }
    raise RpcError(REQUEST_FAILED, container.text("issues.unknownLoader", loader=loader))


def _fabric(container, model, loader_version: str) -> dict[str, Any]:
    """Fabric publishes a complete version profile, so the JSON comes ready made."""
    minecraft = model.version_json.vanilla_name()
    url = FABRIC_PROFILE.format(mc=minecraft, loader=loader_version)
    try:
        profile = container.http.fetch_json(url)
    except Exception as error:  # noqa: BLE001 - reported to the caller
        raise RpcError(REQUEST_FAILED, container.text("errors.loaderProfile", error=error)) from error
    name = f"{minecraft}-fabric{loader_version}"
    return {
        "kind": "profile",
        "name": name,
        "json": profile,
        "downloads": [],
    }


def _forgelike(container, model, loader: str, loader_version: str) -> dict[str, Any]:
    """Forge and NeoForge install with their own installer, run on a Java."""
    minecraft = model.version_json.vanilla_name()
    if loader == "forge":
        url = FORGE_INSTALLER.format(mc=minecraft, forge=loader_version)
    else:
        url = NEOFORGE_INSTALLER.format(version=loader_version)
    return {
        "kind": "installer",
        "name": f"{minecraft}-{loader}-{loader_version}",
        "downloads": [{"url": url, "kind": "installer"}],
        "args": ["-jar", "{installer}", "--installClient", "{core}"],
        "notice": container.text("notices.forgeInstaller"),
    }


def _optifine(container, model, patch: str, values: dict[str, Any]) -> dict[str, Any]:
    minecraft = model.version_json.vanilla_name()
    url = OPTIFINE_INSTALLER.format(mc=minecraft, patch=patch)
    return {
        "kind": "installer",
        "name": f"{minecraft}-OptiFine_{patch}",
        "downloads": [{"url": url, "kind": "installer"}],
        "args": ["-jar", "{installer}"],
        "notice": container.text("notices.optifineInstaller"),
    }


def write_profile(core: str, name: str, profile: dict[str, Any]) -> str:
    """Place a ready-made profile JSON beside the version folder."""
    folder = os.path.join(core, "..", name)
    os.makedirs(folder, exist_ok=True)
    path = os.path.join(folder, name + ".json")
    with open(path, "w", encoding="utf-8") as handle:
        json.dump(profile, handle, ensure_ascii=False, indent=2)
    return path
