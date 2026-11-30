"""CurseForge's MurmurHash2 fingerprint and Modrinth's SHA-1."""

from __future__ import annotations

from mc_launcher.net.hash import sha1_file

MURMUR_SEED = 1
SKIPPED = {9, 10, 13, 32}


def murmur2(data: bytes, seed: int = MURMUR_SEED) -> int:
    """CurseForge's fingerprint: MurmurHash2 over the file without its whitespace."""
    filtered = bytes(byte for byte in data if byte not in SKIPPED)
    length = len(filtered)
    m = 0x5BD1E995
    r = 24
    h = (seed ^ length) & 0xFFFFFFFF
    index = 0
    while length - index >= 4:
        k = (
            filtered[index]
            | (filtered[index + 1] << 8)
            | (filtered[index + 2] << 16)
            | (filtered[index + 3] << 24)
        )
        k = (k * m) & 0xFFFFFFFF
        k ^= k >> r
        k = (k * m) & 0xFFFFFFFF
        h = (h * m) & 0xFFFFFFFF
        h ^= k
        index += 4
    remaining = length - index
    if remaining == 3:
        h ^= filtered[index + 2] << 16
    if remaining >= 2:
        h ^= filtered[index + 1] << 8
    if remaining >= 1:
        h ^= filtered[index]
        h = (h * m) & 0xFFFFFFFF
    h ^= h >> 13
    h = (h * m) & 0xFFFFFFFF
    h ^= h >> 15
    return h


def curseforge_fingerprint(path: str) -> int:
    with open(path, "rb") as handle:
        return murmur2(handle.read())


def modrinth_hash(path: str) -> str:
    return sha1_file(path)
