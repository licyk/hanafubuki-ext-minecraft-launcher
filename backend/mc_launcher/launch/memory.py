"""How much heap the game gets, following PCL's four-step rule."""

from __future__ import annotations

import os
import re

MINIMUM_GB = 0.5


def heap_megabytes(container, model) -> int:
    """The `-Xmx` value in MB for one version."""
    settings = container.settings
    ram_type = settings.instance_int(model.instance_id, "VersionRamType")
    if ram_type == 2:
        ram_type = settings.get_int("LaunchRamType")
    if ram_type == 1:
        custom = settings.instance_int(model.instance_id, "VersionRamCustom")
        if custom <= 0:
            custom = settings.get_int("LaunchRamCustom")
        return int(slider_to_gb(custom) * 1024)
    return int(auto_heap_gb(model) * 1024)


def auto_heap_gb(model) -> float:
    """PCL's automatic target: a share of what the machine has, by mod count."""
    available = available_memory_gb()
    tiers = _tiers(_mod_count(model.game_path))
    for share, tier in ((1.0, tiers[0]), (0.7, tiers[1]), (0.4, tiers[2]), (0.15, tiers[3])):
        if available * share >= tier:
            return max(MINIMUM_GB, min(tier, available * share))
    return max(MINIMUM_GB, available * 0.15)


def _tiers(mod_count: int) -> tuple[float, float, float, float]:
    return (
        MINIMUM_GB + mod_count / 150,
        1.5 + mod_count / 90,
        2.7 + mod_count / 50,
        4.5 + mod_count / 25,
    )


def _mod_count(game: str) -> int:
    mods = os.path.join(game, "mods")
    try:
        return sum(
            1
            for entry in os.listdir(mods)
            if re.search(r"\.(jar|zip|litemod)(\.disabled|\.old)?$", entry, re.IGNORECASE)
        )
    except OSError:
        return 0


def slider_to_gb(value: int) -> float:
    """PCL's slider scale, in GB."""
    if value <= 12:
        return value * 0.1 + 0.3
    if value <= 25:
        return (value - 12) * 0.5 + 1.5
    if value <= 33:
        return (value - 25) + 8
    return (value - 33) * 2 + 16


def available_memory_gb() -> float:
    """Free physical memory, without a third-party module."""
    try:
        import ctypes

        class MemoryStatusEx(ctypes.Structure):
            _fields_ = [
                ("length", ctypes.c_ulong),
                ("memory_load", ctypes.c_ulong),
                ("total_phys", ctypes.c_ulonglong),
                ("avail_phys", ctypes.c_ulonglong),
                ("total_page_file", ctypes.c_ulonglong),
                ("avail_page_file", ctypes.c_ulonglong),
                ("total_virtual", ctypes.c_ulonglong),
                ("avail_virtual", ctypes.c_ulonglong),
                ("avail_extended_virtual", ctypes.c_ulonglong),
            ]

        status = MemoryStatusEx()
        status.length = ctypes.sizeof(MemoryStatusEx)
        if ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(status)):  # type: ignore[attr-defined]
            return status.avail_phys / (1024**3)
    except (AttributeError, OSError):
        pass
    return 4.0


def total_memory_gb() -> float:
    try:
        import ctypes

        class MemoryStatusEx(ctypes.Structure):
            _fields_ = [
                ("length", ctypes.c_ulong),
                ("memory_load", ctypes.c_ulong),
                ("total_phys", ctypes.c_ulonglong),
                ("avail_phys", ctypes.c_ulonglong),
                ("total_page_file", ctypes.c_ulonglong),
                ("avail_page_file", ctypes.c_ulonglong),
                ("total_virtual", ctypes.c_ulonglong),
                ("avail_virtual", ctypes.c_ulonglong),
                ("avail_extended_virtual", ctypes.c_ulonglong),
            ]

        status = MemoryStatusEx()
        status.length = ctypes.sizeof(MemoryStatusEx)
        if ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(status)):  # type: ignore[attr-defined]
            return status.total_phys / (1024**3)
    except (AttributeError, OSError):
        pass
    return 8.0
