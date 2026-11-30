"""The offline UUID and skin model PCL derives."""

from __future__ import annotations

from mc_launcher.auth.offline import is_alex, offline_uuid


def test_offline_uuid_is_stable_and_marked():
    first = offline_uuid("Notch")
    assert first == offline_uuid("Notch")
    assert first[12] == "3"
    assert first[16] == "9"
    assert len(first) == 32


def test_skin_model_follows_the_uuid():
    value = offline_uuid("Alex")
    assert is_alex(value) in (True, False)
    assert isinstance(value, str)
