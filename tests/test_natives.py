"""Unpacking a version's native libraries."""

from __future__ import annotations

import os
import tempfile
import zipfile

from mc_launcher.launch import natives


class _Version:
    def __init__(self, libraries: list[dict]) -> None:
        self.merged = {"libraries": libraries}


def _jar(path: str, names: list[str]) -> None:
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with zipfile.ZipFile(path, "w") as archive:
        for name in names:
            archive.writestr(name, b"binary")


def test_natives_are_copied_from_the_classifier():
    root = tempfile.mkdtemp()
    libraries = os.path.join(root, "libraries")
    relative = "org/lwjgl/lwjgl/1.0/lwjgl-1.0-natives-windows.jar"
    _jar(os.path.join(libraries, *relative.split("/")), ["lwjgl.dll", "META-INF/MANIFEST.MF"])
    version = _Version(
        [
            {
                "name": "org.lwjgl:lwjgl:1.0",
                "downloads": {"classifiers": {"natives-windows": {"path": relative}}},
            }
        ]
    )
    target = os.path.join(root, "natives")
    assert natives.extract(version, libraries, target) == 1
    assert os.path.isfile(os.path.join(target, "lwjgl.dll"))


def test_other_systems_classifiers_are_skipped():
    root = tempfile.mkdtemp()
    libraries = os.path.join(root, "libraries")
    relative = "org/lwjgl/lwjgl/1.0/lwjgl-1.0-natives-linux.jar"
    _jar(os.path.join(libraries, *relative.split("/")), ["liblwjgl.so"])
    version = _Version(
        [
            {
                "name": "org.lwjgl:lwjgl:1.0",
                "downloads": {"classifiers": {"natives-linux": {"path": relative}}},
            }
        ]
    )
    target = os.path.join(root, "natives")
    assert natives.extract(version, libraries, target) == 0


def test_missing_natives_are_reported():
    version = _Version(
        [
            {
                "name": "org.lwjgl:lwjgl:1.0",
                "downloads": {
                    "classifiers": {
                        "natives-windows": {
                            "path": "org/lwjgl/lwjgl/1.0/lwjgl-1.0-natives-windows.jar",
                            "url": "https://example.invalid/natives.jar",
                            "sha1": "d" * 40,
                            "size": 4,
                        }
                    }
                },
            }
        ]
    )
    missing = natives.missing_natives(version, tempfile.mkdtemp())
    assert len(missing) == 1
    assert missing[0]["url"].endswith("natives.jar")
