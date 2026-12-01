"""Build the installable archive and its ``latest.json``.

    python scripts/package.py

The archive holds the package a user installs: the manifest, the backend, the
type descriptors, the settings form, the locales, the images, the help and the
built pages under ``ui/``. Sources, tests and the packaging script stay out.
"""

from __future__ import annotations

import hashlib
import json
import os
import re
import sys
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DIST = ROOT / "dist"

INCLUDED = (
    "hanafubuki-extension.toml",
    "README.md",
    "LICENSE",
    "NOTICE",
    "requirements.txt",
    "backend",
    "types",
    "schemas",
    "locales",
    "images",
    "help",
    "panels",
    "ui",
)
SKIPPED_PARTS = {"__pycache__", ".ruff_cache", ".pytest_cache", "node_modules", ".git"}


def manifest() -> dict:
    try:
        import tomllib
    except ModuleNotFoundError:  # pragma: no cover - Python 3.10
        import tomli as tomllib
    with open(ROOT / "hanafubuki-extension.toml", "rb") as handle:
        return tomllib.load(handle)


def package_files() -> list[Path]:
    files: list[Path] = []
    for entry in INCLUDED:
        path = ROOT / entry
        if path.is_file():
            files.append(path)
            continue
        if not path.is_dir():
            continue
        for candidate in sorted(path.rglob("*")):
            if candidate.is_dir() or not candidate.is_file():
                continue
            if candidate.is_symlink():
                continue
            if SKIPPED_PARTS.intersection(candidate.parts):
                continue
            files.append(candidate)
    return files


def build(out: Path | None = None) -> Path:
    data = manifest()
    out = out or DIST
    out.mkdir(parents=True, exist_ok=True)
    for entry in data.get("contributes", {}).get("ui", []):
        if entry.get("kind") != "frame":
            continue
        target = ROOT / str(entry.get("entry") or "")
        if not target.is_file():
            raise SystemExit(
                f"the built page {target.relative_to(ROOT)} is missing; run the web build first"
            )
    archive = out / f"{data['id']}-{data['version']}.zip"
    with zipfile.ZipFile(archive, "w", zipfile.ZIP_DEFLATED) as bundle:
        for path in package_files():
            bundle.write(path, path.relative_to(ROOT).as_posix())
    latest(out, archive, data)
    return archive


def latest(out: Path, archive: Path, data: dict) -> Path:
    url = (data.get("update") or {}).get("url", "")
    if not url.endswith("/releases/latest/download/latest.json"):
        raise SystemExit("[update] url must point at a release's latest.json")
    digest = hashlib.sha256(archive.read_bytes()).hexdigest()
    download = url.replace(
        "/releases/latest/download/latest.json",
        f"/releases/download/v{data['version']}/{archive.name}",
    )
    payload = [
        {
            "version": data["version"],
            "download_url": download,
            "sha256": digest,
            "platform": "any",
            "architecture": "any",
        }
    ]
    path = out / "latest.json"
    path.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
    return path


def check_manifest(data: dict) -> None:
    """A few things the store checks too, worth failing here instead."""
    pattern = re.compile(r"^[a-z0-9-]+(\.[a-z0-9-]+)+$")
    if not pattern.match(data.get("id", "")):
        raise SystemExit(f"the id {data.get('id')!r} is not reverse-DNS")
    if data.get("engines", {}).get("api") != 2:
        raise SystemExit("a Python backend needs engines.api = 2")


def main() -> int:
    data = manifest()
    check_manifest(data)
    archive = build()
    print(archive)
    return 0


if __name__ == "__main__":
    sys.exit(main())
