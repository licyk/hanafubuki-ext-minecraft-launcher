"""CurseForge's fingerprint algorithm."""

from __future__ import annotations

from mc_launcher.resources.fingerprint import murmur2


def test_murmur_of_four_zero_bytes():
    """A fixed input gives a fixed fingerprint; this value is pinned on purpose."""
    assert murmur2(b"\x00\x00\x00\x00") == 9299090


def test_murmur_of_empty_input_is_the_seed_mixed():
    """With no bytes, only the seed and the length reach the final steps."""
    assert murmur2(b"") == 1540447798


def test_murmur_matches_the_textbook_algorithm():
    """`hello` hashes to a value checked against a plain MurmurHash2 implementation."""
    assert murmur2(b"hello") == 2788266382


def test_whitespace_bytes_are_ignored():
    assert murmur2(b"ab") == murmur2(b"a\tb")
    assert murmur2(b"ab") == murmur2(b"a b")


def test_fingerprint_is_unsigned_32_bit():
    value = murmur2(b"the quick brown fox jumps over the lazy dog")
    assert 0 <= value < 2**32
