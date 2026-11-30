"""PCL's export rules: ordered include and exclude patterns."""

from __future__ import annotations

import fnmatch
import re
from dataclasses import dataclass
from typing import Iterable


@dataclass
class Rule:
    """One pattern; a leading `!` means exclude, and the last match wins."""

    pattern: str
    exclude: bool = False

    def matches(self, relative: str) -> bool:
        text = relative.replace("\\", "/")
        return _match(self.pattern, text)


def parse(rules: str | Iterable[str]) -> list[Rule]:
    """Read a rule string as PCL writes it: `|`-separated, `!` for exclusion."""
    pieces = rules.split("|") if isinstance(rules, str) else list(rules)
    parsed: list[Rule] = []
    for piece in pieces:
        text = piece.strip().replace("\\", "/")
        if not text:
            continue
        exclude = text.startswith("!")
        if exclude:
            text = text[1:]
        parsed.append(Rule(text, exclude))
    return parsed


def allowed(relative: str, rules: list[Rule]) -> bool:
    """Whether a file is exported: the last rule that matches decides."""
    verdict = False
    for rule in rules:
        if rule.matches(relative):
            verdict = not rule.exclude
    return verdict


def _match(pattern: str, relative: str) -> bool:
    """A pattern matches a file, or anything under it when it names a folder."""
    if pattern.endswith("/"):
        return relative == pattern[:-1] or relative.startswith(pattern)
    if fnmatch.fnmatchcase(relative, pattern):
        return True
    if fnmatch.fnmatchcase(relative, pattern + "/*"):
        return True
    return bool(re.fullmatch(_translate(pattern), relative))


def _translate(pattern: str) -> str:
    """`*` and `?` are wildcards; everything else is literal, case-insensitively."""
    escaped = re.escape(pattern).replace(r"\*", ".*").replace(r"\?", ".")
    return "(?i)" + escaped
