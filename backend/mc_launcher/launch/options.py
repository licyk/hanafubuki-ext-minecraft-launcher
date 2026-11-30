"""The choices the launch and install forms offer."""

from __future__ import annotations

from typing import Any


def launch_options(container, instance: dict[str, Any]) -> dict[str, list[str]]:
    """Every `optionsSource` this backend answers, for one instance."""
    return {
        "minecraftVersions": _minecraft_versions(container),
        "loaderVersions": _loader_versions(container, instance),
        "optifineVersions": _optifine_versions(container, instance),
        "accounts": _accounts(container),
    }


def _minecraft_versions(container) -> list[str]:
    from mc_launcher.download import mojang

    try:
        return mojang.version_ids(container)
    except Exception:  # noqa: BLE001 - an offline form still opens
        return []


def _loader_versions(container, instance: dict[str, Any]) -> list[str]:
    from mc_launcher.download import loaders

    version = _install_value(container, instance, "minecraftVersion")
    loader = _install_value(container, instance, "loaderType")
    if not version or loader in ("", "vanilla", "optifine"):
        return []
    try:
        return loaders.versions_for(container, loader, version)
    except Exception:  # noqa: BLE001
        return []


def _optifine_versions(container, instance: dict[str, Any]) -> list[str]:
    from mc_launcher.download import loaders

    version = _install_value(container, instance, "minecraftVersion")
    if not version:
        return []
    try:
        return loaders.versions_for(container, "optifine", version)
    except Exception:  # noqa: BLE001
        return []


def _accounts(container) -> list[str]:
    if container.accounts is None:
        return []
    return [account.get("name", "") for account in container.accounts.names()]


def _install_value(container, instance: dict[str, Any], key: str) -> str:
    """A parameter's value for this instance, from the host's projection."""
    instance_id = (instance or {}).get("id")
    if instance_id and container.host is not None:
        try:
            values = container.host.instance_configuration(instance_id).get("values") or {}
            if key in values:
                return str(values.get(key) or "")
        except Exception:  # noqa: BLE001 - an unconfigured instance answers nothing
            pass
    return ""
