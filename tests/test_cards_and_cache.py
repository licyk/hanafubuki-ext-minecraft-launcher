"""Card grouping and the version cache."""

from __future__ import annotations

import os
import tempfile

from mc_launcher.instance import cache
from mc_launcher.instance.cards import group, grouped


def _card(name: str, **extra):
    return {"name": name, "version": name, **extra}


def test_starred_cards_come_first():
    cards = grouped([_card("1.20.1"), _card("favourite", isStar=True)])
    assert cards[0]["name"] == "favourite"
    assert cards[0]["group"] == "star"


def test_loaders_rank_above_vanilla():
    cards = grouped([_card("1.20.1"), _card("1.20.1-forge", state="Forge")])
    assert cards[0]["group"] == "api"


def test_hidden_versions_go_last():
    cards = grouped([_card("hidden", displayType=1), _card("1.20.1")])
    assert cards[-1]["group"] == "hidden"


def test_errors_and_fools_keep_their_place():
    assert group(_card("x", state="Error")) == "error"
    assert group(_card("x", state="Fool")) == "fool"
    assert group(_card("x", state="Snapshot")) == "rubbish"


def test_cache_round_trip():
    root = tempfile.mkdtemp()
    entries = [{"name": "1.20.1", "mtime": 1700000000}]
    stamp = cache.signature(entries)
    cache.write(root, "/mc", stamp, [_card("1.20.1")])
    loaded = cache.read(root, "/mc")
    assert loaded is not None
    assert loaded["signature"] == stamp
    assert loaded["cards"][0]["name"] == "1.20.1"


def test_cache_signature_changes_with_a_new_version():
    first = cache.signature([{"name": "1.20.1", "mtime": 1}])
    second = cache.signature([{"name": "1.20.1", "mtime": 1}, {"name": "1.20.2", "mtime": 2}])
    assert first != second
