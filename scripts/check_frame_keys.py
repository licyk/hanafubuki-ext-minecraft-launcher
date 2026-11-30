"""Check that every message key a page uses exists in both locales.

    python scripts/check_frame_keys.py

The pages read their strings from the backend, which sends the locales it
ships. A key that is missing there shows as its own name, so this looks for the
keys the sources mention and reports the ones no locale has.
"""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
KEY = re.compile(r"""(?<![A-Za-z0-9_])t\(\s*["']([a-zA-Z0-9_]+(?:\.[a-zA-Z0-9_]+)*)["']""")
TEXT = re.compile(r"""\.text\(\s*["']([a-zA-Z0-9_]+(?:\.[a-zA-Z0-9_]+)*)["']""")
USED_IN = (ROOT / "web" / "src", ROOT / "backend" / "mc_launcher")


def locales() -> dict[str, dict]:
    found: dict[str, dict] = {}
    for path in sorted((ROOT / "locales").glob("*.json")):
        found[path.stem] = json.loads(path.read_text(encoding="utf-8"))
    return found


def keys_in_sources() -> set[str]:
    used: set[str] = set()
    for root in USED_IN:
        for path in root.rglob("*"):
            if path.suffix not in (".ts", ".vue", ".py") or "node_modules" in path.parts:
                continue
            try:
                text = path.read_text(encoding="utf-8")
            except OSError:
                continue
            used.update(KEY.findall(text))
            used.update(TEXT.findall(text))
    return used


def lookup(table: dict, key: str) -> bool:
    current: object = table
    for part in key.split("."):
        if not isinstance(current, dict):
            return False
        current = current.get(part)
    return isinstance(current, str)


def main() -> int:
    tables = locales()
    if not tables:
        print("no locales found")
        return 1
    used = keys_in_sources()
    missing: list[str] = []
    for key in sorted(used):
        for name, table in tables.items():
            if not lookup(table, key):
                missing.append(f"{name}: {key}")
    if missing:
        print("\n".join(missing))
        print(f"{len(missing)} missing keys")
        return 1
    print(f"{len(used)} keys are present in every locale")
    return 0


if __name__ == "__main__":
    sys.exit(main())
