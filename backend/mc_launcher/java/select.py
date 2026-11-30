"""Choosing the Java a version launches with."""

from __future__ import annotations

import os
from typing import Any

from hanafubuki_extension import REQUEST_FAILED, RpcError

from mc_launcher.java import detect, requirement
from mc_launcher.mcversion.compare import VersionRange, java_major


def choose(container, model) -> dict[str, Any]:
    """The Java for this version: the user's choice, the instance's own, or a fitting one."""
    settings = container.settings
    instance_id = model.instance_id
    mode = settings.instance_int(instance_id, "VersionArgumentJavaV2")

    if mode == 2:
        found = detect.check(_instance_java(model))
        if found is None:
            raise RpcError(REQUEST_FAILED, container.text("errors.instanceJavaMissing"))
        return found

    if mode == 3:
        chosen = settings.instance_str(instance_id, "VersionArgumentJavaSelect")
        found = detect.check(chosen) if chosen else None
        if found is None:
            raise RpcError(REQUEST_FAILED, container.text("errors.javaMissing", path=chosen))
        return found

    wanted = requirement.for_version(container, model)
    for entry in _java_list(container):
        version = str(entry.get("version") or "")
        if wanted.contains(java_major(version)):
            found = detect.check(str(entry.get("path") or ""))
            if found is not None:
                return found

    if wanted.minimum is not None:
        raise RpcError(
            REQUEST_FAILED,
            container.text("errors.javaRequired", range=wanted.describe()),
        )
    for entry in _java_list(container):
        found = detect.check(str(entry.get("path") or ""))
        if found is not None:
            return found
    raise RpcError(REQUEST_FAILED, container.text("errors.noJava"))


def scan(container) -> list[dict[str, Any]]:
    """Search the usual places and remember what works, as PCL does."""
    removed = {
        os.path.normcase(str(entry.get("path") or ""))
        for entry in container.settings.get("JavaRemovedList") or []
        if isinstance(entry, dict)
    }
    found: list[dict[str, Any]] = []
    seen: set[str] = set()
    for root in detect.candidate_folders():
        for executable in detect.find_executables(root):
            key = os.path.normcase(executable)
            if key in seen or key in removed:
                continue
            seen.add(key)
            checked = detect.check(executable)
            if checked is not None:
                found.append(checked)
    found.sort(key=lambda item: abs(java_major(item["version"]) - 21))
    container.settings.set("JavaList", found)
    return found


def _java_list(container) -> list[dict[str, Any]]:
    entries = container.settings.get("JavaList")
    if not isinstance(entries, list):
        return []
    return [entry for entry in entries if isinstance(entry, dict) and entry.get("path")]


def _instance_java(model) -> str:
    folder = model.java_dir
    if folder:
        name = "java.exe" if os.name == "nt" else "java"
        candidate = os.path.join(folder, name)
        if os.path.isfile(candidate):
            return candidate
        candidate = os.path.join(folder, "bin", name)
        if os.path.isfile(candidate):
            return candidate
    return ""
