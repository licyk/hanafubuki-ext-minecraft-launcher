"""Argument building and de-duplication."""

from __future__ import annotations

from mc_launcher.launch.arguments import dedupe, split, split_server, supports_quick_play


def test_split_respects_quotes_and_escapes():
    assert split('-Dfoo="a b" -Xmx2G') == ["-Dfoo=a b", "-Xmx2G"]


def test_dedupe_keeps_the_last_value():
    assert dedupe(["-Xmx1G", "-Xms512M", "-Xmx2G"]) == ["-Xms512M", "-Xmx2G"]


def test_dedupe_keeps_distinct_flags():
    assert dedupe(["--width", "854", "--height", "480"]) == ["--width", "854", "--height", "480"]


def test_server_port_defaults_to_25565():
    assert split_server("mc.example.com") == ("mc.example.com", 25565)
    assert split_server("mc.example.com:25566") == ("mc.example.com", 25566)


def test_full_width_colon_is_accepted():
    assert split_server("mc.example.com：25570") == ("mc.example.com", 25570)


def test_quick_play_needs_a_new_enough_release():
    assert supports_quick_play("2023-06-12T13:25:51+00:00") is True
    assert supports_quick_play("2021-01-14T00:00:00+00:00") is False
