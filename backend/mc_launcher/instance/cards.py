"""PCL's card grouping: which folder a version belongs in, and the order."""

from __future__ import annotations

from typing import Any

API_STATES = ("Forge", "NeoForge", "Fabric", "LiteLoader")

RANKS = {
    "star": 0,
    "api": 1,
    "original": 2,
    "rubbish": 3,
    "fool": 4,
    "error": 5,
    "hidden": 6,
}


def group(card: dict[str, Any]) -> str:
    """The card a version is listed under, by PCL's rules."""
    if card.get("isStar"):
        return "star"
    state = card.get("state") or "Original"
    if state == "Error":
        return "error"
    if state == "Fool":
        return "fool"
    if state in API_STATES:
        return "api"
    if state in ("Old", "Snapshot"):
        return "rubbish"
    return "original"


def order(card: dict[str, Any]) -> tuple:
    """Starred, then loaders, then normal, unimportant, fools, errors, hidden."""
    folder = "hidden" if card.get("displayType") == 1 else card.get("group") or group(card)
    return (RANKS.get(folder, 2), str(card.get("version") or card.get("name") or ""))


def grouped(cards: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Cards sorted into PCL's order, each labelled with its group."""
    for card in cards:
        card["group"] = "hidden" if card.get("displayType") == 1 else group(card)
    return sorted(cards, key=order)
