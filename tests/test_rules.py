"""The export rules: ordered include and exclude patterns."""

from __future__ import annotations

from mc_launcher.resources import rules


def test_a_folder_rule_covers_its_files():
    compiled = rules.parse("mods/")
    assert rules.allowed("mods/example.jar", compiled) is True
    assert rules.allowed("config/example.toml", compiled) is False


def test_exclusion_wins_when_it_comes_later():
    compiled = rules.parse("mods/|!mods/*.disabled")
    assert rules.allowed("mods/example.jar", compiled) is True
    assert rules.allowed("mods/old.jar.disabled", compiled) is False


def test_a_later_include_wins_back():
    compiled = rules.parse("mods/|!mods/*.disabled|mods/keep.jar")
    assert rules.allowed("mods/keep.jar", compiled) is True


def test_glob_patterns_match():
    compiled = rules.parse("*.log|LICEN*")
    assert rules.allowed("debug.log", compiled) is True
    assert rules.allowed("LICENSE", compiled) is True
    assert rules.allowed("other.txt", compiled) is False
