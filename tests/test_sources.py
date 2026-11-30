"""Choosing and rewriting a download source."""

from __future__ import annotations

from mc_launcher.net.sources import (
    BMCLAPI,
    MOJANG_LIBRARIES,
    MIRROR_FIRST,
    OFFICIAL_FIRST,
    asset_urls,
    library_urls,
    no_parallel,
    ordered,
    rewrite,
)


def test_order_follows_the_preference():
    urls = ["https://a/x", "https://b/x"]
    assert [source.url for source in ordered(urls, OFFICIAL_FIRST)][0] == "https://a/x"
    assert [source.url for source in ordered(urls, MIRROR_FIRST)][0] == "https://b/x"


def test_mirror_rewrites_official_urls():
    url = MOJANG_LIBRARIES + "/net/example/1/example-1.jar"
    assert rewrite(url, BMCLAPI) == BMCLAPI + "/libraries/net/example/1/example-1.jar"


def test_unknown_urls_are_left_alone():
    assert rewrite("https://example.invalid/x", BMCLAPI) == "https://example.invalid/x"


def test_asset_objects_have_two_homes():
    urls = asset_urls("abcdef0123")
    assert urls[0].endswith("/ab/abcdef0123")
    assert len(urls) == 2


def test_library_urls_include_the_maven_mirror():
    urls = library_urls("net/example/1/example-1.jar")
    assert any("/maven/" in url for url in urls)


def test_throttling_hosts_are_single_threaded():
    assert no_parallel("https://bmclapi2.bangbang93.com/x") is True
    assert no_parallel("https://piston-meta.mojang.com/x") is False
