"""The exported error report and its redaction."""

from __future__ import annotations

import os
import tempfile
import zipfile

from mc_launcher.container import Container
from mc_launcher.launch.crash_report import compose, export, redact


class _Model:
    name = "1.20.1"

    def __init__(self, game: str) -> None:
        self.game_path = game


def test_tokens_are_redacted():
    text = "--accessToken abc123\nhello\nAuthorization: Bearer x"
    cleaned = redact(text)
    assert "abc123" not in cleaned
    assert "Bearer x" not in cleaned
    assert "hello" in cleaned


def test_report_archive_holds_the_output():
    container = Container(data_dir=tempfile.mkdtemp())
    game = tempfile.mkdtemp()
    target = os.path.join(tempfile.mkdtemp(), "report.zip")
    path = export(container, _Model(game), ["line one"], "reason", target)
    with zipfile.ZipFile(path) as bundle:
        names = bundle.namelist()
        assert "summary.json" in names
        assert "game-output.txt" in names


def test_compose_lists_crash_reports():
    game = tempfile.mkdtemp()
    folder = os.path.join(game, "crash-reports")
    os.makedirs(folder)
    with open(os.path.join(folder, "crash-2024.txt"), "w", encoding="utf-8") as handle:
        handle.write("boom")
    summary = compose(Container(data_dir=tempfile.mkdtemp()), _Model(game), ["boom"], "boom")
    assert summary["reason"] == "boom"
    assert len(summary["crashReports"]) == 1
