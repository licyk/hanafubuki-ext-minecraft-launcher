"""What a version's management sections can ask the backend to do."""

from __future__ import annotations

import os
import shutil
from typing import Any

from mc_launcher.errors import REQUEST_FAILED, RpcError
from mc_launcher.instance import registry


def manage(
    container, operation: str, instance: dict[str, Any], values: dict[str, Any]
) -> str | dict[str, Any] | None:
    """Run one operation of the version type."""
    instance_id = (instance or {}).get("id", "")
    from mc_launcher.instance import registry

    model = registry.find(container, instance_id)
    if model is None:
        raise RpcError(REQUEST_FAILED, container.text("errors.unknownInstance"))
    if operation == "export-script":
        from mc_launcher.launch.batch import write_launch_script

        path = write_launch_script(container, model)
        return container.text("notices.scriptWritten", path=path)
    if operation == "fix-files":
        from mc_launcher.launch.fix import fix_files

        return fix_files(container, model)
    if operation == "check-mod-updates":
        from mc_launcher.resources.local_mods import check_updates

        return check_updates(container, model)
    if operation == "open-folder":
        return {"folder": model.game_path}
    if operation == "install-loader":
        loader = str(values.get("loader") or "")
        loader_version = str(values.get("version") or "")
        if not loader or not loader_version:
            raise RpcError(-32602, container.text("issues.loaderVersionRequired"))
        from mc_launcher.download import loader_install

        plan = loader_install.plan(container, model, loader, loader_version, values)
        if plan["kind"] == "profile":
            path = loader_install.write_profile(model.core, plan["name"], plan["json"])
            return container.text("notices.loaderProfileWritten", path=path)
        if plan.get("downloads"):
            first = plan["downloads"][0]
            target = os.path.join(container.data_dir, "loaders", os.path.basename(str(first["url"])))
            container.downloads.enqueue(
                title=plan["name"], url=str(first["url"]), path=target
            )
            return container.text("notices.loaderQueued", name=plan["name"])
        return plan.get("notice") or ""
    if operation == "install-modpack":
        path = str(values.get("path") or "")
        if not path:
            raise RpcError(-32602, container.text("errors.modpackPathRequired"))
        from mc_launcher.download import modpack_install

        result = modpack_install.install(container, path, model.core, overwrite=bool(values.get("overwrite")))
        return container.text("notices.modpackInstalled", count=result["copied"])
    if operation == "export-modpack":
        from mc_launcher.resources import export

        path = export.export_modpack(container, model, str(values.get("path") or ""))
        return container.text("notices.modpackExported", path=path)
    raise RpcError(-32602, f"no operation `{operation}`")


def rename(container, model, new_name: str) -> dict[str, Any]:
    """Rename a version folder and keep its JSON and PCL's settings in step."""
    cleaned = (new_name or "").strip()
    if not cleaned or cleaned in (".", "..") or any(char in cleaned for char in '<>:"/\\|?*'):
        raise RpcError(-32602, container.text("errors.badName", name=new_name))
    parent = os.path.dirname(model.core.rstrip("\\/"))
    target = os.path.join(parent, cleaned)
    if os.path.exists(target):
        raise RpcError(REQUEST_FAILED, container.text("errors.nameTaken", name=cleaned))
    shutil.move(model.core, target)
    old_json = os.path.join(target, model.name + ".json")
    new_json = os.path.join(target, cleaned + ".json")
    if os.path.isfile(old_json):
        os.replace(old_json, new_json)
    registry.forget(model.instance_id)
    return {"path": target, "name": cleaned}


def delete(container, model, permanent: bool = False) -> dict[str, Any]:
    """Remove a version folder, to the recycle bin unless the user said otherwise."""
    try:
        if permanent:
            shutil.rmtree(model.core, ignore_errors=True)
        else:
            _recycle(model.core)
    except OSError as error:
        raise RpcError(REQUEST_FAILED, str(error)) from error
    registry.forget(model.instance_id)
    return {"path": model.core}


def _recycle(path: str) -> None:
    """Send a folder to the recycle bin, when send2trash is available."""
    try:
        from send2trash import send2trash  # type: ignore[import-not-found]

        send2trash(path)
        return
    except Exception:  # noqa: BLE001 - fall back to a plain removal
        raise OSError('Recycle bin unavailable; choose explicit permanent removal instead')
