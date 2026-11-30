"""Where a file comes from: PCL's official and mirror ordering, and failover."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

BMCLAPI = "https://bmclapi2.bangbang93.com"
MOJANG_LIBRARIES = "https://libraries.minecraft.net"
MOJANG_RESOURCES = "https://resources.download.minecraft.net"
MOJANG_META = "https://launchermeta.mojang.com"
MOJANG_PISTON_META = "https://piston-meta.mojang.com"
MOJANG_PISTON_DATA = "https://piston-data.mojang.com"
MCIM = "https://mod.mcimirror.top"

# Source preference, from PCL's `ToolDownloadSource`.
MIRROR_FIRST = 0
AUTO = 1
OFFICIAL_FIRST = 2


@dataclass
class Source:
    """One place a file can be fetched from."""

    id: int
    url: str
    fail_count: int = 0
    single_thread: bool = False
    failed: bool = False


def ordered(urls: list[str], preference: int) -> list[Source]:
    """The sources in the order the user's preference asks for."""
    if preference == OFFICIAL_FIRST:
        candidates = list(urls)
    elif preference == MIRROR_FIRST:
        candidates = list(reversed(urls))
    else:
        candidates = list(urls)
    return [Source(index, url) for index, url in enumerate(candidates) if url]


def no_parallel(host: str) -> bool:
    """Hosts where PCL opens a single connection: they throttle or break ranges."""
    lowered = (host or "").lower()
    return any(
        marker in lowered
        for marker in ("bmclapi", "github.com", "optifine.net", "meloong.com", "pcl2-server")
    )


def rewrite(url: str, mirror: str) -> str:
    """Point an official URL at the mirror that serves the same file."""
    if not mirror or not url:
        return url
    replacements = {
        MOJANG_LIBRARIES + "/": mirror.rstrip("/") + "/libraries/",
        MOJANG_RESOURCES + "/": mirror.rstrip("/") + "/assets/",
        MOJANG_META + "/": mirror.rstrip("/") + "/",
        MOJANG_PISTON_META + "/": mirror.rstrip("/") + "/",
        MOJANG_PISTON_DATA + "/": mirror.rstrip("/") + "/",
    }
    for official, replacement in replacements.items():
        if url.startswith(official):
            return replacement + url[len(official):]
    return url


def mirror_for(container) -> str:
    """The mirror the user's settings imply, or an empty string."""
    preference = container.settings.get_int("ToolDownloadSource")
    version_preference = container.settings.get_int("ToolDownloadVersion")
    if preference == OFFICIAL_FIRST and version_preference == OFFICIAL_FIRST:
        return ""
    return BMCLAPI


def asset_urls(hash_value: str) -> list[str]:
    """The two places an asset object lives."""
    prefix = hash_value[:2]
    return [
        f"{MOJANG_RESOURCES}/{prefix}/{hash_value}",
        f"{BMCLAPI}/assets/{prefix}/{hash_value}",
    ]


def library_urls(relative: str, official: str | None = None) -> list[str]:
    """The places a library lives; a Maven coordinate may be absent officially."""
    urls = [official] if official else []
    urls.append(f"{BMCLAPI}/libraries/{relative}")
    urls.append(f"{BMCLAPI}/maven/{relative}")
    if official:
        urls.append(f"{MOJANG_LIBRARIES}/{relative}")
    return [url for url in urls if url]
