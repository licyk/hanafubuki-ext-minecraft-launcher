"""The version's own update check: is a newer Minecraft or loader available."""

from __future__ import annotations

from typing import Any

from mc_launcher.mcversion.compare import compare


def check_update(container, values: dict[str, Any], instance: dict[str, Any]) -> dict[str, Any]:
    """Compare the installed Minecraft version with the newest release."""
    from mc_launcher.download import mojang
    from mc_launcher.instance import registry

    instance_id = (instance or {}).get("id", "")
    model = registry.find(container, instance_id) if instance_id else None
    current = str(values.get("minecraftVersion") or "")
    if model is not None and not current:
        try:
            current = model.version_json.vanilla_name()
        except Exception:  # noqa: BLE001 - an unreadable version simply reports nothing
            current = ""
    try:
        manifest = mojang.manifest(container)
    except Exception as error:  # noqa: BLE001 - an offline check reports why
        raise error
    latest = next(
        (
            str(entry.get("id"))
            for entry in manifest.get("versions") or []
            if entry.get("type") == "release"
        ),
        "",
    )
    return {
        "current": current,
        "latest": latest,
        "hasUpdate": bool(current and latest and compare(latest, current) > 0),
        "notes": container.text("notices.releaseNewest") if latest else "",
    }
