"""Building the JVM and game arguments, as PCL builds them."""

from __future__ import annotations

import re
from typing import Any, Callable

from mc_launcher.mcversion.compare import java_major

_GC_PATTERN = re.compile(
    r"-XX:[+-]?(Use\w+GC|ZGenerational|UseCompactObjectHeaders|G1\w+Percent|G1\w+Size"
    r"|(Max|Min)(GCPauseMillis|HeapFreeRatio))"
    )

# Flags whose value is a separate argument; every other flag carries its own.
PAIRED_FLAGS = frozenset(
    {
        "-cp",
        "-classpath",
        "--username",
        "--version",
        "--gameDir",
        "--assetsDir",
        "--assetIndex",
        "--uuid",
        "--accessToken",
        "--clientId",
        "--xuid",
        "--width",
        "--height",
        "--server",
        "--port",
        "--quickPlayMultiplayer",
        "--tweakClass",
        "-Xbootclasspath/a",
        "-javaagent",
        "-Djava.library.path",
    }
)


def jvm_arguments(
    *,
    version,
    values: dict[str, Any],
    java: dict[str, Any],
    ram: int,
    settings,
    instance_settings: Callable[[str, Any], Any],
    launch_values: dict[str, Any],
    natives_dir: str,
) -> list[str]:
    """The JVM flags before the main class."""
    major = java_major(str(java.get("version") or ""))
    arguments = _from_json(version, "jvm", values)
    if not arguments:
        arguments = [f"-Djava.library.path={natives_dir}", "-cp", values["classpath"]]
    arguments.append(f"-Xmx{max(512, ram)}m")
    arguments.extend(gc_flags(major, _gc_choice(settings, instance_settings)))
    if major >= 17:
        arguments.append("-Dlog4j2.formatMsgNoLookups=true")
    arguments.append(encoding_flag(java))
    custom = _custom_jvm(settings, instance_settings)
    if custom:
        arguments.extend(custom)
    return dedupe(arguments)


def game_arguments(
    *,
    version,
    values: dict[str, Any],
    extra: str,
    fullscreen: bool,
    server: str,
    version_release: str,
) -> list[str]:
    """The game's own arguments after the main class."""
    legacy = version.merged.get("minecraftArguments")
    if isinstance(legacy, str) and legacy.strip():
        arguments = split(legacy)
    else:
        arguments = _from_json(version, "game", values)
    if extra:
        arguments.extend(split(extra))
    if fullscreen or values.get("fullscreen"):
        arguments.append("--fullscreen")
    if server:
        host, port = split_server(server)
        if supports_quick_play(version_release):
            arguments.extend(["--quickPlayMultiplayer", f"{host}:{port}"])
        else:
            arguments.extend(["--server", host, "--port", str(port)])
    return dedupe(arguments)


def gc_flags(major: int, choice: int) -> list[str]:
    """The garbage collector flags for PCL's numbered choices."""
    flags: list[str] = []
    if choice == 2:
        flags.append("-XX:+UseG1GC")
    elif choice in (0, 1):
        if major >= 21:
            flags.extend(["-XX:+UseZGC", "-XX:+ZGenerational"])
        elif major >= 15 and choice == 0:
            flags.append("-XX:+UseZGC")
        else:
            flags.append("-XX:+UseG1GC")
    elif choice == 4:
        flags.extend(
            [
                "-XX:+UseG1GC",
                "-XX:-UseAdaptiveSizePolicy",
                "-XX:MaxGCPauseMillis=50",
                "-XX:-OmitStackTraceInFastThrow",
            ]
        )
    if major >= 24:
        flags.append("-XX:+UseCompactObjectHeaders")
    return flags


def encoding_flag(java: dict[str, Any]) -> str:
    name = str(java.get("encoding") or "UTF-8").upper()
    if name in ("GBK", "GB2312", "GB18030"):
        name = "GB18030"
    return f"-Dfile.encoding={name}"


def split(text: str) -> list[str]:
    """Split a user's argument string, respecting quotes and escapes."""
    parts: list[str] = []
    current = ""
    quoted = False
    index = 0
    while index < len(text):
        char = text[index]
        if char == "\\" and index + 1 < len(text) and text[index + 1] == '"':
            current += '"'
            index += 2
            continue
        if char == '"':
            quoted = not quoted
            index += 1
            continue
        if char.isspace() and not quoted:
            if current:
                parts.append(current)
                current = ""
            index += 1
            continue
        current += char
        index += 1
    if current:
        parts.append(current)
    return parts


def dedupe(arguments: list[str]) -> list[str]:
    """Drop a repeated flag: the last value wins, as PCL's own dedupe does."""
    pairs: list[tuple[str, str | None]] = []
    index = 0
    while index < len(arguments):
        argument = arguments[index]
        if index + 1 < len(arguments) and argument in PAIRED_FLAGS:
            pairs.append((argument, arguments[index + 1]))
            index += 2
            continue
        pairs.append((argument, None))
        index += 1
    last: dict[str, int] = {}
    for position, (argument, value) in enumerate(pairs):
        last[identity(argument)] = position
    result: list[str] = []
    for position in sorted(last.values()):
        argument, value = pairs[position]
        result.append(argument)
        if value is not None:
            result.append(value)
    return result


def split_server(server: str) -> tuple[str, int]:
    """`host:port`, accepting the full-width colon PCL accepts."""
    text = (server or "").strip().replace("：", ":").replace("。", ".")
    host, _, port = text.partition(":")
    try:
        return host, int(port) if port else 25565
    except ValueError:
        return host, 25565


def supports_quick_play(release_time: str) -> bool:
    return (release_time or "") >= "2023-04-04"


def is_flag(argument: str) -> bool:
    return argument.startswith("-") and not re.fullmatch(r"-\d+(\.\d+)?", argument)


def identity(argument: str) -> str:
    """What a flag is the same *as*: its name, so `-Xmx1G` and `-Xmx2G` collide."""
    for prefix in ("-Xmx", "-Xms", "-Xmn", "-Xss"):
        if argument.startswith(prefix):
            return prefix
    if argument.startswith("-XX:") or argument.startswith("-D"):
        return argument.split("=", 1)[0]
    return argument


def _gc_choice(settings, instance_settings: Callable[[str, Any], Any]) -> int:
    global_choice = settings.get_int("LaunchAdvanceGC")
    instance_choice = instance_settings("AdvanceGC", 0)
    if not isinstance(instance_choice, int) or not instance_choice:
        return global_choice
    return {1: 0, 2: 1, 3: 2, 5: 4, 4: 3}.get(instance_choice, global_choice)


def _custom_jvm(settings, instance_settings: Callable[[str, Any], Any]) -> list[str]:
    custom = str(instance_settings("AdvanceJvm", "") or "")
    if not custom:
        custom = settings.get_str("LaunchAdvanceJvm")
    return split(custom)


def _from_json(version, section: str, values: dict[str, Any]) -> list[str]:
    arguments = version.merged.get("arguments")
    if not isinstance(arguments, dict):
        return []
    entries = arguments.get(section)
    if not isinstance(entries, list):
        return []
    result: list[str] = []
    for entry in entries:
        if isinstance(entry, str):
            result.append(substitute(entry, values))
        elif isinstance(entry, dict) and rules_allow(entry.get("rules")):
            value = entry.get("value")
            if isinstance(value, str):
                result.append(substitute(value, values))
            elif isinstance(value, list):
                result.extend(substitute(str(item), values) for item in value)
    return result


def rules_allow(rules: Any) -> bool:
    """Whether a library or argument applies here: Windows, x64, no demo."""
    if not isinstance(rules, list):
        return True
    allowed = True
    for rule in rules:
        if not isinstance(rule, dict):
            continue
        action = rule.get("action") == "allow"
        if os_rule_matches(rule.get("os") or {}) and features_match(rule.get("features") or {}):
            allowed = action
    return allowed


def os_rule_matches(os_rule: dict[str, Any]) -> bool:
    if not os_rule:
        return True
    name = str(os_rule.get("name") or "").lower()
    if name and name != "windows":
        return False
    arch = str(os_rule.get("arch") or "").lower()
    if arch and arch not in ("x86_64", "amd64"):
        return False
    return True


def features_match(features: dict[str, Any]) -> bool:
    for key, wanted in features.items():
        if key in ("is_demo_user", "quick_play") and wanted:
            return False
    return True


def substitute(text: str, values: dict[str, Any]) -> str:
    def replace(match: re.Match[str]) -> str:
        return str(values.get(match.group(1), match.group(0)))

    return re.sub(r"\$\{([a-zA-Z0-9_]+)\}", replace, text)
