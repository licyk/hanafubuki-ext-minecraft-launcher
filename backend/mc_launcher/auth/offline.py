"""Offline accounts: the UUID PCL derives, and the skin model it implies."""

from __future__ import annotations

import hashlib
import uuid


def offline_uuid(name: str) -> str:
    """PCL's offline UUID: a stable hash with version 3 and variant 9 markers."""
    digest = hashlib.md5(("OfflinePlayer:" + name).encode("utf-8")).hexdigest()
    chars = list(digest)
    chars[12] = "3"
    chars[16] = "9"
    return "".join(chars)


def dashed(value: str) -> str:
    """A UUID with its dashes, as the game expects on the command line."""
    try:
        return str(uuid.UUID(value))
    except (ValueError, AttributeError):
        return value


def is_alex(uuid_hex: str) -> bool:
    """PCL's skin model bit: the XOR of four nibbles decides slim or classic."""
    digits = [int(char, 16) for char in uuid_hex if char in "0123456789abcdefABCDEF"]
    if len(digits) < 32:
        return False
    return (digits[7] ^ digits[15] ^ digits[23] ^ digits[31]) % 2 == 1
