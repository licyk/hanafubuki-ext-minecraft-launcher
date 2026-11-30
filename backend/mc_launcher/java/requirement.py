"""Which Java a version needs, by PCL's own table."""

from __future__ import annotations

from mc_launcher.mcversion.compare import VersionRange, compare


def for_version(container, model) -> VersionRange:
    """The Java range a version requires, most specific rule first."""
    settings = container.settings
    instance_id = model.instance_id
    if settings.instance_int(instance_id, "VersionArgumentJavaV2") == 1:
        text = settings.instance_str(instance_id, "VersionArgumentJavaRange")
        if text:
            return VersionRange.parse(text)

    try:
        version = model.version_json
    except Exception:  # noqa: BLE001 - an unreadable version falls back to the newest rule
        return VersionRange(21, None)
    name = version.vanilla_name()
    loaders = version.loaders()
    java_version = (version.merged.get("javaVersion") or {})
    major = java_version.get("majorVersion") if isinstance(java_version, dict) else None
    if isinstance(major, int) and major > 0:
        return VersionRange(major, None)
    if "forge" in loaders and _at_least(name, "1.18"):
        return VersionRange(17, None)
    if "neoforge" in loaders:
        return VersionRange(21, None)
    if "fabric" in loaders and _at_least(name, "1.20.5"):
        return VersionRange(21, None)
    if _at_least(name, "1.20.5"):
        return VersionRange(21, None)
    if _at_least(name, "1.18-pre2"):
        return VersionRange(17, None)
    if _at_least(name, "1.17"):
        return VersionRange(16, None)
    if _at_least(name, "1.12"):
        return VersionRange(8, None)
    return VersionRange(8, 9)


def _at_least(version: str, other: str) -> bool:
    return compare(version, other) >= 0
