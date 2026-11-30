"""Reading a Java installation's version, bitness and encoding."""

from __future__ import annotations

import os
import re
import subprocess
from typing import Any

_VERSION = re.compile(r'version "([^"]+)"')
_ENCODING = re.compile(r"^\s*(?:file|native)\.encoding\s*=\s*(\S+)", re.MULTILINE)


def check(executable: str, timeout: float = 20.0) -> dict[str, Any] | None:
    """Ask a Java for its properties; ``None`` when it is not a usable 64-bit runtime."""
    if not os.path.isfile(executable):
        return None
    flags = {"creationflags": 0x08000000} if os.name == "nt" else {}
    try:
        completed = subprocess.run(
            [executable, "-XshowSettings:properties", "-version"],
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=timeout,
            **flags,
        )
    except (OSError, subprocess.SubprocessError):
        return None
    output = (completed.stdout or "") + (completed.stderr or "")
    lowered = output.lower()
    if "/lib/ext exists" in lowered or "a fatal error" in lowered or lowered.startswith("error: "):
        return None
    match = _VERSION.search(output)
    if not match:
        return None
    if "64-bit" not in output and "amd64" not in lowered:
        return None
    encoding_match = _ENCODING.search(output)
    return {
        "path": executable,
        "folder": os.path.dirname(executable),
        "version": match.group(1),
        "encoding": encoding_match.group(1) if encoding_match else "UTF-8",
    }


def candidate_folders() -> list[str]:
    """Where a Java is usually installed, as PCL searches."""
    home = os.path.expanduser("~")
    roots = [
        os.path.join(home, ".minecraft", "runtime"),
        os.path.join(home, ".hmcl", "java"),
        os.path.join(home, "AppData", "Roaming", "PrismLauncher", "java"),
        os.path.join(home, "AppData", "Roaming", "ModrinthApp", "meta"),
        os.path.join(home, ".jdks"),
        os.path.join(home, ".sdkman", "candidates", "java"),
        os.environ.get("JAVA_HOME", ""),
        os.environ.get("JDK_HOME", ""),
    ]
    for program_files in (
        os.environ.get("ProgramFiles", r"C:\Program Files"),
        os.environ.get("ProgramFiles(x86)", r"C:\Program Files (x86)"),
        os.environ.get("ProgramW6432", r"C:\Program Files"),
    ):
        roots.extend(
            [
                os.path.join(program_files, "Java"),
                os.path.join(program_files, "Eclipse Adoptium"),
                os.path.join(program_files, "Amazon Corretto"),
                os.path.join(program_files, "Zulu"),
                os.path.join(program_files, "Microsoft"),
            ]
        )
    return [root for root in roots if root and os.path.isdir(root)]


def find_executables(root: str, depth: int = 4) -> list[str]:
    """Every `java.exe`/`java` below a folder, without following reparse points."""
    name = "java.exe" if os.name == "nt" else "java"
    found: list[str] = []
    root_depth = root.rstrip("\\/").count(os.sep)
    for current, directories, files in os.walk(root):
        if current.count(os.sep) - root_depth >= depth:
            directories[:] = []
        directories[:] = [
            entry
            for entry in directories
            if not os.path.islink(os.path.join(current, entry)) and not entry.startswith(".")
        ]
        if name in files:
            path = os.path.join(current, name)
            if os.path.isfile(path):
                found.append(path)
        if len(found) > 64:
            break
    return found
