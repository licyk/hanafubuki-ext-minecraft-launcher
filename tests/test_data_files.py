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


def test_settings_form_fields_have_texts():
    fields = _load("schemas", "settings.json")
    english = _load("locales", "en.json")
    for field in fields:
        label = field.get("label") or {}
        if label.get("kind") == "key":
            key = label["key"].replace("ext.io.github.licyk.minecraft-launcher.", "")
            assert _lookup(english, key), field["key"]


def test_panels_declare_blocks():
    launch = _load("panels", "launch.json")
    assert launch["id"] == "launch"
    kinds = [block["kind"] for block in launch["blocks"]]
    assert "status" in kinds
    assert "actions" in kinds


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
