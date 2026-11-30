"""The April Fools versions PCL names by hand."""

from __future__ import annotations

FOOL_DESCRIPTIONS = {
    "2.0": "2.0（2010 愚人节）",
    "15w14a": "15w14a（2015 愚人节：爱与拥抱更新）",
    "1.rv-pre1": "1.RV-Pre1（2016 愚人节：时髦更新）",
    "3d shareware v1.34": "3D Shareware v1.34（2019 愚人节）",
    "20w14infinite": "20w14infinite（2020 愚人节：无限维度）",
    "22w13oneblockatatime": "22w13oneBlockAtATime（2022 愚人节：一块方块）",
    "23w13a_or_b": "23w13a_or_b（2023 愚人节：投票更新）",
    "24w14potato": "24w14potato（2024 愚人节：土豆更新）",
    "25w14craftmine": "25w14craftmine（2025 愚人节：合成我的世界）",
}


def is_fool(version: str) -> bool:
    lowered = (version or "").lower()
    return lowered in FOOL_DESCRIPTIONS or "oneblockatatime" in lowered or "potato" in lowered


def describe(version: str) -> str:
    lowered = (version or "").lower()
    for key, text in FOOL_DESCRIPTIONS.items():
        if lowered == key.lower():
            return text
    return version or ""
