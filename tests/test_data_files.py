"""The package's data files: locales, schemas and panels."""

from __future__ import annotations

import json
import os

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def _load(*parts: str):
    with open(os.path.join(ROOT, *parts), encoding="utf-8") as handle:
        return json.load(handle)


def test_locales_share_their_keys():
    english = _load("locales", "en.json")
    chinese = _load("locales", "zh.json")
    assert _keys(english) == _keys(chinese)


def test_every_frame_string_exists_in_both_locales():
    english = _load("locales", "en.json")
    chinese = _load("locales", "zh.json")
    for key in ("panel.start", "panel.stop", "panel.ready", "errors.noJava", "notices.launching"):
        assert _lookup(english, key), key
        assert _lookup(chinese, key), key


def test_native_manifest_and_provider():
    manifest = _load("extension.json")
    assert manifest["engines"]["hanafubuki"] == ">=0.5.4"
    assert manifest["frontend"]["entry"] == "dist/index.js"
    assert manifest["backend"]["runtime"] == "python"
    descriptor = _load("backend","mc_launcher","descriptor.json")
    assert descriptor["name"] == "minecraft"
    assert not os.path.exists(os.path.join(ROOT,"hanafubuki-extension.toml"))


def test_native_strings_exist():
    for locale in ("en", "zh"):
        data = _load("locales", locale + ".json")
        for key in ("native.settingsHelp","native.openLauncher","native.description",
                    "native.overview","native.settings","native.mods","native.export"):
            assert _lookup(data,key)


def _keys(value, prefix: str = "") -> set[str]:
    found: set[str] = set()
    if isinstance(value, dict):
        for key, inner in value.items():
            found |= _keys(inner, f"{prefix}.{key}" if prefix else key)
    else:
        found.add(prefix)
    return found


def _lookup(table, key: str) -> str:
    current = table
    for part in key.split("."):
        if not isinstance(current, dict):
            return ""
        current = current.get(part)
    return current if isinstance(current, str) else ""


def test_native_status_does_not_claim_launch_readiness():
    assert _load("locales", "en.json")["panel"]["ready"] == "Launch readiness not yet verified"
    assert _load("locales", "zh.json")["panel"]["ready"] == "\u542f\u52a8\u6761\u4ef6\u5c1a\u672a\u6821\u9a8c"
    for locale in ("en", "zh"):
        data = _load("locales", locale + ".json")
        for key in ("refresh", "loading", "search", "scanJava"):
            assert data["native"][key]
