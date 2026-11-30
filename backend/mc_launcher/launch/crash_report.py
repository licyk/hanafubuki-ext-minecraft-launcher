"""Composing the error report PCL's crash dialog offers to export."""

from __future__ import annotations

import json
import os
import zipfile
from typing import Any

REDACTED = ("accessToken", "access_token", "refresh_token", "password", "Authorization")


def compose(container, model, log_tail: list[str], reason: str) -> dict[str, Any]:
    """What the crash dialog shows: the reason, the log tail and where it came from."""
    return {
        "instance": model.name,
        "reason": reason,
        "logTail": log_tail[-200:],
        "crashReports": _recent_reports(model.game_path),
    }


def export(container, model, log_tail: list[str], reason: str, path: str) -> str:
    """Write an archive a user can hand to someone else, with tokens redacted."""
    directory = os.path.dirname(path)
    if directory:
        os.makedirs(directory, exist_ok=True)
    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as bundle:
        bundle.writestr("summary.json", json.dumps({"reason": reason, "instance": model.name}, ensure_ascii=False, indent=2))
        bundle.writestr("game-output.txt", redact("\n".join(log_tail)))
        for report in _recent_reports(model.game_path)[:3]:
            try:
                bundle.write(report, "crash-reports/" + os.path.basename(report))
            except OSError:
                continue
        bundle.writestr("launcher.json", json.dumps({"platform": container.platform}, indent=2))
    return path


def redact(text: str) -> str:
    """Strip anything that looks like a token, as PCL's log filter does."""
    lines: list[str] = []
    for line in text.splitlines():
        lowered = line.lower()
        marker = next((item for item in REDACTED if item.lower() in lowered), "")
        if marker:
            head, separator, _ = line.partition(marker)
            lines.append(f"{head}{marker}{separator or ':'} ***")
            continue
        lines.append(line)
    return "\n".join(lines)


def _recent_reports(game: str, limit: int = 5) -> list[str]:
    folder = os.path.join(game, "crash-reports")
    found: list[tuple[float, str]] = []
    try:
        for entry in os.listdir(folder):
            path = os.path.join(folder, entry)
            if not os.path.isfile(path):
                continue
            try:
                found.append((os.path.getmtime(path), path))
            except OSError:
                continue
    except OSError:
        return []
    found.sort(reverse=True)
    return [path for _, path in found[:limit]]
