"""Minecraft version strings, the way PCL compares them."""

from __future__ import annotations

import re
from typing import Iterable

_TOKEN = re.compile(r"[0-9]+|[A-Za-z]+")
_SPECIAL = {"rc": -1, "pre": -2, "snapshot": -3, "experimental": -4}


def tokens(version: str) -> list[int]:
    """Split a version into comparable parts, as ``McUtils.CompareVersion`` does."""
    parts: list[int] = []
    for chunk in _TOKEN.findall(version or ""):
        if chunk.isdigit():
            parts.append(int(chunk))
        else:
            lowered = chunk.lower()
            parts.append(_SPECIAL.get(lowered, 0))
    return parts


def compare(left: str, right: str) -> int:
    """-1, 0 or 1: which version string is newer."""
    left_parts, right_parts = tokens(left), tokens(right)
    for index in range(max(len(left_parts), len(right_parts))):
        left_value = left_parts[index] if index < len(left_parts) else 0
        right_value = right_parts[index] if index < len(right_parts) else 0
        if left_value != right_value:
            return 1 if left_value > right_value else -1
    return 0


def compare_at_least(version: str, other: str) -> bool:
    return compare(version, other) >= 0


def java_major(version: str) -> int:
    """The major number of a Java version such as `1.8.0_51` or `21.0.7`."""
    parts = tokens(version)
    if not parts:
        return 0
    if parts[0] == 1 and len(parts) > 1:
        return parts[1]
    return parts[0]


class VersionRange:
    """PCL's `ValueRange(Of Version)`: at least, less than, or both."""

    def __init__(self, minimum: int | None = None, maximum: int | None = None) -> None:
        self.minimum = minimum
        self.maximum = maximum

    def contains(self, major: int) -> bool:
        if self.minimum is not None and major < self.minimum:
            return False
        if self.maximum is not None and major >= self.maximum:
            return False
        return True

    def __bool__(self) -> bool:
        return self.minimum is not None or self.maximum is not None

    def describe(self) -> str:
        if self.minimum is not None and self.maximum is not None:
            return f">={self.minimum} <{self.maximum}"
        if self.minimum is not None:
            return f">={self.minimum}"
        if self.maximum is not None:
            return f"<{self.maximum}"
        return ""

    @classmethod
    def parse(cls, text: str) -> "VersionRange":
        """Read PCL's own range syntax, e.g. `>=17 <22` or `8-`."""
        minimum: int | None = None
        maximum: int | None = None
        for piece in (text or "").replace(",", " ").split():
            piece = piece.strip()
            if not piece:
                continue
            if piece.startswith(">="):
                minimum = _int(piece[2:], minimum)
            elif piece.startswith(">"):
                minimum = _int(piece[1:], minimum, plus=1)
            elif piece.startswith("<="):
                maximum = _int(piece[2:], maximum, plus=1)
            elif piece.startswith("<"):
                maximum = _int(piece[1:], maximum)
            elif "-" in piece and not piece.startswith("-"):
                low, _, high = piece.partition("-")
                minimum = _int(low, minimum)
                if high:
                    maximum = _int(high, maximum, plus=1)
            elif piece.isdigit():
                minimum = _int(piece, minimum)
        return cls(minimum, maximum)


def _int(text: str, current: int | None, plus: int = 0) -> int | None:
    try:
        return int(text.strip()) + plus
    except (TypeError, ValueError):
        return current


def highest(candidates: Iterable[str]) -> str:
    chosen = ""
    for candidate in candidates:
        if not chosen or compare(candidate, chosen) > 0:
            chosen = candidate
    return chosen
