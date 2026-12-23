"""Compare grammar patterns, which the models write in several ways."""

from __future__ import annotations

import re
import unicodedata
from collections.abc import Iterable

_IGNORED = re.compile(r"[~〜\s]")
_SLASH = re.compile(r"/(?![^(]*\))")  # not inside brackets


def _forms(pattern: str) -> set[str]:
    # NFKC also turns full-width slashes, brackets and ～ into the plain ones.
    parts = _SLASH.split(unicodedata.normalize("NFKC", pattern))
    return {form for part in parts if (form := _IGNORED.sub("", part))}


def same_pattern(a: str, b: str) -> bool:
    """Whether two patterns are the same, or share a part around a slash.

    Only 〜, spaces and full-width forms are ignored. A wrong match would hide grammar that is
    new to the learner, and a missed one only shows a note again.

    Args:
        a: Grammar pattern, e.g. 〜によると.
        b: Another one, e.g. 〜によると / 〜によれば.

    Returns:
        True if they match.
    """
    return not _forms(a).isdisjoint(_forms(b))


def is_known(pattern: str, known: Iterable[str]) -> bool:
    """Whether the learner knows a pattern.

    Args:
        pattern: Grammar pattern.
        known: Patterns the learner knows.

    Returns:
        True if one of them is the same.
    """
    return any(same_pattern(pattern, k) for k in known)


def distinct_patterns(patterns: Iterable[str]) -> list[str]:
    """Leave out patterns that are another spelling of an earlier one.

    Args:
        patterns: Grammar patterns.

    Returns:
        The first spelling of each, in order.
    """
    found: list[str] = []
    for pattern in patterns:
        if not is_known(pattern, found):
            found.append(pattern)
    return found
