"""The `.bat` script PCL's "export launch script" writes."""

from __future__ import annotations

import os


def write_launch_script(container, model) -> str:
    """Write `<core>/Launch.bat`, which runs exactly what the launcher would."""
    from mc_launcher.launch.command import build_command

    account = container.accounts.current() if container.accounts else None
    if account and account.get("type") == "ms":
        from mc_launcher.errors import REQUEST_FAILED, RpcError
        raise RpcError(REQUEST_FAILED, "Exporting a Microsoft-authenticated launch script would expose a secret.")
    plan = build_command(container, model)
    path = os.path.join(model.core, "Launch.bat")
    lines = [
        "@echo off",
        "chcp 65001 >nul",
        f'cd /d "{plan["cwd"]}"',
    ]
    for name, value in (plan.get("env") or {}).items():
        lines.append(f'set "{name}={value}"')
    lines.append(_quote(plan["argv"]))
    lines.append("pause")
    with open(path, "w", encoding="gb18030", errors="replace", newline="\r\n") as handle:
        handle.write("\n".join(lines))
    return path


def _quote(argv: list[str]) -> str:
    parts: list[str] = []
    for argument in argv:
        parts.append(f'"{argument}"' if " " in argument else argument)
    return " ".join(parts)
