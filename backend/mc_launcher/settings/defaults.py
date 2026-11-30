"""Every setting the launcher keeps, with PCL's key names and defaults.

The names match Plain Craft Launcher's own keys so an existing installation can
be read and written without a translation table (see ``docs/06``).
"""

from __future__ import annotations

from typing import Any

# key -> (default, kind); kind is "bool" | "int" | "str" | "json"
GLOBAL: dict[str, tuple[Any, str]] = {
    # credentials and network, entered in the extension's settings page
    "CurseForgeKey": ("", "str"),
    "MicrosoftClientId": ("", "str"),
    "Proxy": ("", "str"),
    # folders
    "LaunchFolders": ("", "str"),
    "LaunchFolderSelect": ("", "str"),
    # launch
    "LaunchArgumentIndieV2": (4, "int"),
    "LaunchArgumentTitle": ("", "str"),
    "LaunchArgumentInfo": ("PCL", "str"),
    "LaunchArgumentPriority": (1, "int"),
    "LaunchArgumentWindowType": (1, "int"),
    "LaunchArgumentWindowWidth": (854, "int"),
    "LaunchArgumentWindowHeight": (480, "int"),
    "LaunchRamType": (0, "int"),
    "LaunchRamCustom": (15, "int"),
    "LaunchAdvanceJvm": (
        "-XX:-OmitStackTraceInFastThrow -Djdk.lang.Process.allowAmbiguousCommands=True "
        "-Dfml.ignoreInvalidMinecraftCertificates=True -Dfml.ignorePatchDiscrepancies=True",
        "str",
    ),
    "LaunchAdvanceGame": ("", "str"),
    "LaunchAdvanceGC": (4, "int"),
    "LaunchAdvanceRun": ("", "str"),
    "LaunchAdvanceRunWait": (True, "bool"),
    "LaunchAdvanceDisableJLW": (False, "bool"),
    "LaunchAdvanceDisableLUA": (False, "bool"),
    "LaunchSkinType": (0, "int"),
    "LaunchSkinID": ("", "str"),
    "LaunchSkinSlim": (False, "bool"),
    # java
    "JavaList": ([], "json"),
    "JavaRemovedList": ([], "json"),
    # downloads
    "ToolDownloadSource": (1, "int"),
    "ToolDownloadVersion": (1, "int"),
    "ToolDownloadThread": (63, "int"),
    "ToolDownloadSpeed": (42, "int"),
    "ToolDownloadMod": (2, "int"),
    "ToolDownloadTranslateV2": (1, "int"),
    "ToolModLocalNameStyle": (0, "int"),
    "ToolDownloadCert": (False, "bool"),
    # account
    "LoginType": (0, "int"),
    "LoginLegacyName": ("", "str"),
    "LoginMsJson": ({}, "json"),
    "LoginMsSelected": ("", "str"),
    "LoginEmail": ("", "str"),
    # caches
    "CacheMsV2OAuthRefresh": ("", "str"),
    "CacheMsV2Access": ("", "str"),
    "CacheMsV2Uuid": ("", "str"),
    "CacheMsV2Name": ("", "str"),
    "CacheMsV2Expires": (0, "int"),
    "CacheMsV2ProfileJson": ({}, "json"),
    # hints
    "HintBuy": (False, "bool"),
    "HintUpdateMod": (False, "bool"),
    "HintIndieSetup": (False, "bool"),
    "HintHide": (False, "bool"),
    "HintModifyInstanceWarning": (False, "bool"),
}

# The per-version settings, stored in the instance's own store.
INSTANCE: dict[str, tuple[Any, str]] = {
    "VersionArgumentIndieV2": (False, "bool"),
    "VersionArgumentTitle": ("", "str"),
    "VersionArgumentInfo": ("", "str"),
    "VersionArgumentJavaV2": (0, "int"),
    "VersionArgumentJavaRange": ("", "str"),
    "VersionArgumentJavaSelect": ("", "str"),
    "VersionRamType": (2, "int"),
    "VersionRamCustom": (15, "int"),
    "VersionRamOptimize": (0, "int"),
    "VersionServerLogin": (0, "int"),
    "VersionServerNide": ("", "str"),
    "VersionServerAuthServer": ("", "str"),
    "VersionServerAuthRegister": ("", "str"),
    "VersionServerAuthName": ("", "str"),
    "VersionServerEnter": ("", "str"),
    "VersionAdvanceJvm": ("", "str"),
    "VersionAdvanceGame": ("", "str"),
    "VersionAdvanceGC": (0, "int"),
    "VersionAdvanceRun": ("", "str"),
    "VersionAdvanceRunWait": (True, "bool"),
    "VersionAdvanceDisableModUpdate": (False, "bool"),
    "VersionAdvanceAssetsV2": (False, "bool"),
    "VersionAdvanceDisableJLW": (False, "bool"),
    "VersionAdvanceDisableLUA": (False, "bool"),
    # instance metadata that PCL keeps in the version's Setup.ini
    "DisplayType": (0, "int"),
    "Logo": ("", "str"),
    "LogoCustom": ("", "str"),
    "CustomInfo": ("", "str"),
    "IsStar": (False, "bool"),
}


def coerce(kind: str, value: Any) -> Any:
    """Read a stored value as its kind, falling back to the default when unusable."""
    if kind == "bool":
        if isinstance(value, bool):
            return value
        if isinstance(value, str):
            return value.strip().lower() in {"true", "1", "yes"}
        return bool(value)
    if kind == "int":
        try:
            return int(value)
        except (TypeError, ValueError):
            return None
    if kind == "json":
        return value
    return "" if value is None else str(value)
