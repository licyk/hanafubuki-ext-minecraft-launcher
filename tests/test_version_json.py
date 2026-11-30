"""Naming and merging a version's JSON, as PCL does."""

from __future__ import annotations

import json
import os
import tempfile

from mc_launcher.instance.json_merge import VersionJson
from tests.support import fixture, make_version_folder


def test_vanilla_keeps_its_own_name():
    root = tempfile.mkdtemp()
    core = make_version_folder(root, "1.20.1", fixture("version-vanilla.json"))
    version = VersionJson.load(core, "1.20.1")
    assert version.vanilla_name() == "1.20.1"
    assert version.state() == "Original"
    assert version.main_class() == "net.minecraft.client.main.Main"


def test_child_inherits_the_parents_name_and_libraries():
    root = tempfile.mkdtemp()
    make_version_folder(root, "1.20.1", fixture("version-vanilla.json"))
    core = make_version_folder(root, "1.20.1-forge-47.2.0", fixture("version-forge.json"))
    version = VersionJson.load(core, "1.20.1-forge-47.2.0")
    assert version.vanilla_name() == "1.20.1"
    assert "forge" in version.loaders()
    assert version.state() == "Forge"
    names = [entry.get("name") for entry in version.merged.get("libraries") or []]
    assert "net.minecraftforge:forge:1.20.1-47.2.0" in names


def test_hmcl_patches_are_merged():
    root = tempfile.mkdtemp()
    core = make_version_folder(root, "1.16.5-custom", fixture("version-hmcl-patches.json"))
    version = VersionJson.load(core, "1.16.5-custom")
    assert version.vanilla_name() == "1.16.5"
    assert version.state() == "Forge"


def test_missing_json_raises():
    root = tempfile.mkdtemp()
    core = os.path.join(root, "versions", "absent")
    os.makedirs(core)
    try:
        VersionJson.load(core, "absent")
    except FileNotFoundError:
        return
    raise AssertionError("a missing version JSON must raise")


def test_name_from_client_version_field():
    root = tempfile.mkdtemp()
    data = {"mainClass": "x.Y", "clientVersion": "1.19.4", "type": "release"}
    core = make_version_folder(root, "custom", data)
    assert VersionJson.load(core, "custom").vanilla_name() == "1.19.4"
