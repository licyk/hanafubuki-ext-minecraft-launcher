"""Crash reports: what PCL would tell the user after a failed start."""

from __future__ import annotations

import os
from typing import Any


def report_crash(container, instance_id: str, log_tail: list[str]) -> None:
    """Look for a fresh crash report and tell the user the first thing that explains it."""
    from mc_launcher.instance import registry

    model = registry.find(container, instance_id)
    if model is None:
        return
    lines = list(log_tail)
    report = _latest_crash_report(model.game_path)
    if report:
        try:
            with open(report, encoding="utf-8", errors="replace") as handle:
                lines.extend(handle.read().splitlines()[:600])
        except OSError:
            pass
    if not lines:
        return
    reason = analyze(lines)
    if reason:
        container.events.notify(reason, "error")


def analyze(lines: list[str]) -> str:
    """The first rule that explains these lines, as a sentence."""
    text = "\n".join(lines)
    for marker, message in RULES:
        if marker in text:
            return message
    return ""


RULES: tuple[tuple[str, str], ...] = (
    ("java.lang.UnsupportedClassVersionError", "Java 版本过低，请换用更高的 Java。"),
    ("has been compiled by a more recent version", "Java 版本过低，请换用更高的 Java。"),
    ("Unsupported class file major version", "Java 版本过高或与模组不兼容。"),
    ("java.lang.OutOfMemoryError", "内存不足，请在版本设置中调高内存分配。"),
    ("Pixel format not accelerated", "显卡驱动过旧，无法创建 OpenGL 上下文。"),
    ("The game crashed whilst initializing the mod environment", "模组初始化失败，请检查模组是否匹配该游戏版本。"),
    ("Missing or unsupported mandatory dependencies", "缺少前置模组，请安装提示中列出的依赖。"),
    ("java.lang.NoSuchMethodError", "模组与游戏版本不匹配，出现了缺失的方法。"),
    ("java.lang.NoClassDefFoundError", "缺少类文件，通常是模组缺少前置或文件损坏。"),
    ("Caused by: java.lang.ClassNotFoundException", "缺少类文件，通常是模组缺少前置或文件损坏。"),
    ("Mod resolution failed", "模组解析失败，通常是缺少前置或版本冲突。"),
    ("Duplicate mods found", "存在重复的模组文件，请删除多余的那个。"),
    ("The game crashed whilst rendering overlay", "渲染界面时崩溃，通常是某个模组的界面出错。"),
    ("EXCEPTION_ACCESS_VIOLATION", "显卡驱动或图形库崩溃，请更新驱动并检查光影/渲染模组。"),
    ("Failed to create display", "无法创建游戏窗口，请检查显卡驱动。"),
    ("Could not find or load main class", "启动参数中的主类不存在，版本文件可能损坏。"),
)


def _latest_crash_report(game: str) -> str:
    for candidate in (
        os.path.join(game, "crash-reports"),
        os.path.join(game, "logs"),
    ):
        newest = ""
        newest_time = 0.0
        try:
            for entry in os.listdir(candidate):
                if not entry.lower().endswith((".txt", ".log")):
                    continue
                path = os.path.join(candidate, entry)
                try:
                    modified = os.path.getmtime(path)
                except OSError:
                    continue
                if modified > newest_time:
                    newest, newest_time = path, modified
        except OSError:
            continue
        if newest and os.path.basename(candidate) == "crash-reports":
            return newest
    return ""
