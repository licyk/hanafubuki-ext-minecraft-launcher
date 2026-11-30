"""Planning what an instance installs.

The host runs a plan's steps and refuses any path that leaves its component, so
the plan writes only what belongs to the instance: the version JSON and the
loader marker. The bulk (client jar, libraries, assets, the loader's own files)
is completed by this backend's own downloader before a launch, which is PCL's
``DlClientFix`` and the only way to keep PCL's multi-threaded behaviour
(``docs/05-pcl-download-subsystem.md`` §6, ``docs/08-implementation-plan.md`` §2.3).
"""

from __future__ import annotations

import os
from typing import Any

from hanafubuki_extension import REQUEST_FAILED, RpcError


def install_plan(
    container, kind: str, values: dict[str, Any], instance: dict[str, Any]
) -> list[dict[str, Any]]:
    """The steps that give an empty folder its version JSON and loader marker."""
    version_name = str(values.get("minecraftVersion") or "").strip()
    if not version_name:
        raise RpcError(REQUEST_FAILED, container.text("issues.versionRequired"))
    loader = str(values.get("loaderType") or "vanilla")
    loader_version = str(
        values.get("loaderVersion") or values.get("optifineVersion") or ""
    ).strip()

    from mc_launcher.download import mojang

    data = mojang.version_json(container, version_name)
    steps: list[dict[str, Any]] = [
        {
            "kind": "write-file",
            "path": "{component.core}/" + version_name + ".json",
            "content": mojang.dump(data),
            "title": container.text("steps.versionJson"),
        }
    ]
    if loader != "vanilla" and loader_version:
        steps.append(
            {
                "kind": "write-file",
                "path": "{component.core}/PCL/loader.txt",
                "content": (
                    "loader=" + loader + "\n"
                    "version=" + loader_version + "\n"
                    "minecraft=" + version_name + "\n"
                    "isolation=" + ("true" if values.get("isolation") else "false") + "\n"
                ),
                "title": container.text("steps.loader"),
            }
        )
    return steps


def game_root(core: str) -> str:
    """The `.minecraft` folder a version folder lives in."""
    return os.path.dirname(os.path.dirname(core.rstrip("\\/")))
