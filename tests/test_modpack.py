"""Reading the six modpack formats and confining their overrides."""

from __future__ import annotations

import json
import os
import tempfile
import zipfile

import pytest

from mc_launcher.download import modpack


def _archive(files: dict[str, object]) -> str:
    path = os.path.join(tempfile.mkdtemp(), "pack.zip")
    with zipfile.ZipFile(path, "w") as bundle:
        for name, content in files.items():
            payload = content if isinstance(content, bytes) else json.dumps(content).encode("utf-8")
            bundle.writestr(name, payload)
    return path


def test_modrinth_modpack_is_read():
    path = _archive(
        {
            "modrinth.index.json": {
                "formatVersion": 1,
                "name": "Test Pack",
                "versionId": "1.0",
                "dependencies": {"minecraft": "1.20.1", "fabric-loader": "0.15.0"},
                "files": [
                    {
                        "path": "mods/example.jar",
                        "hashes": {"sha1": "a" * 40},
                        "downloads": ["https://example.invalid/example.jar"],
                        "fileSize": 10,
                    }
                ],
            },
            "overrides/config/example.toml": b"a = 1",
        }
    )
    pack = modpack.read(path)
    assert pack.format == modpack.FORMAT_MODRINTH
    assert pack.minecraft == "1.20.1"
    assert pack.loader == "fabric"
    assert pack.files[0]["sha1"] == "a" * 40


def test_curseforge_modpack_is_read():
    path = _archive(
        {
            "manifest.json": {
                "name": "CF Pack",
                "version": "2.0",
                "minecraft": {
                    "version": "1.19.2",
                    "modLoaders": [{"id": "forge-43.2.0", "primary": True}],
                },
                "files": [{"projectID": 1, "fileID": 2, "required": True}],
            },
            "overrides/mods/example.jar": b"x",
        }
    )
    pack = modpack.read(path)
    assert pack.format == modpack.FORMAT_CURSEFORGE
    assert pack.loader == "forge"
    assert pack.loader_version == "43.2.0"


def test_mmc_modpack_is_read():
    path = _archive(
        {
            "mmc-pack.json": {
                "name": "Prism",
                "components": [
                    {"uid": "net.minecraft", "version": "1.18.2"},
                    {"uid": "net.fabricmc.fabric-loader", "version": "0.14.0"},
                ],
            },
            "minecraft/mods/example.jar": b"x",
        }
    )
    pack = modpack.read(path)
    assert pack.format == modpack.FORMAT_MMC
    assert pack.loader == "fabric"


def test_mcbbs_modpack_is_read():
    path = _archive(
        {
            "mcbbs.packmeta": {
                "addons": {"game": "1.16.5", "forge": "36.2.34"},
                "launchInfo": {"title": "MCBBS Pack"},
            }
        }
    )
    pack = modpack.read(path)
    assert pack.format == modpack.FORMAT_MCBBS
    assert pack.loader == "forge"


def test_unknown_archive_is_reported():
    path = _archive({"readme.txt": b"nothing here"})
    assert modpack.read(path).format == modpack.FORMAT_UNKNOWN


def test_safe_target_refuses_an_escape():
    root = os.path.realpath(tempfile.mkdtemp())
    assert modpack.safe_target(root, "mods/example.jar").startswith(root)
    with pytest.raises(ValueError):
        modpack.safe_target(root, "../outside.txt")
