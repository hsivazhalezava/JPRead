"""Recurring terms of the SCP stories, from data/scp_terms.yaml (docs/areas/sources.md)."""

from __future__ import annotations

from pathlib import Path

import yaml
from pydantic import TypeAdapter

_TERMS = TypeAdapter(dict[str, str])


def load_terms(path: Path) -> dict[str, str]:
    """Read the glossary.

    Args:
        path: The file. A missing file means no terms.

    Returns:
        English by Japanese term.

    Raises:
        ValueError: If the file does not map terms to text.
    """
    if not path.exists():
        return {}
    return _TERMS.validate_python(yaml.safe_load(path.read_text("utf-8")) or {})


def terms_note(text: str, terms: dict[str, str]) -> str:
    """The terms a text uses, as one line for a prompt.

    Args:
        text: Japanese text.
        terms: English by Japanese term.

    Returns:
        For example "財団 = the Foundation, 収容 = containment", or "none".
    """
    return ", ".join(f"{ja} = {en}" for ja, en in terms.items() if ja in text) or "none"
