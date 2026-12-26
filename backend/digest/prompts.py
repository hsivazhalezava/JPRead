"""Prompts live in prompts/*.md, in Git (docs/areas/app.md).

File format:

    version: 3
    === system ===
    ...
    === user ===
    ... $placeholders (string.Template) ...

Untrusted text (article text, drafts) is passed through `fence`, which removes anything
that looks like one of our delimiter tags, so the text cannot close its own block.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import Path
from string import Template

from digest.models import Source

_DELIMITER_TAGS = re.compile(
    r"[<＜]\s*[/／]?\s*(title|source_text|draft|candidates|previous_draft|problems|unlisted"
    r"|sentences|words|translations|known_words|known_grammar|new_grammar|previous_answer|errors)"
    r"\b[^<>＜＞]*[>＞]",
    re.IGNORECASE,
)


def fence(text: str) -> str:
    """Remove our delimiter tags from untrusted text.

    Args:
        text: Untrusted text.

    Returns:
        The text without the tags.
    """
    # Removing a tag can join the text around it into a new one, so repeat until none is left.
    removed = 1
    while removed:
        text, removed = _DELIMITER_TAGS.subn("", text)
    return text


@dataclass(frozen=True)
class Prompt:
    name: str
    version: str
    system: str
    user: Template

    @property
    def tag(self) -> str:
        """Name and version, used to tag traces.

        Returns:
            "name@version".
        """
        return f"{self.name}@{self.version}"

    def render(self, **values: object) -> tuple[str, str]:
        """Fill the user template.

        Args:
            **values: Placeholder values, converted with str().

        Returns:
            The system and user prompts.

        Raises:
            KeyError: If a placeholder has no value.
        """
        return self.system, self.user.substitute({k: str(v) for k, v in values.items()})


def load_prompt(path: Path) -> Prompt:
    """Parse a prompt file.

    Args:
        path: Markdown file in the format described in the module docstring.

    Returns:
        The prompt.

    Raises:
        ValueError: If the version or a section is missing.
    """
    text = path.read_text(encoding="utf-8")
    header, _, rest = text.partition("=== system ===")
    m = re.search(r"version:\s*(\S+)", header)
    if not m or "=== user ===" not in rest:
        raise ValueError(f"{path} must start with 'version: N' and have system and user sections.")
    system, _, user = rest.partition("=== user ===")
    return Prompt(path.stem, m[1], system.strip(), Template(user.strip()))


class Prompts:
    def __init__(self, directory: Path) -> None:
        self.curator = load_prompt(directory / "curator.md")
        self.curator_scp = load_prompt(directory / "curator_scp.md")
        self.simplifier = load_prompt(directory / "simplifier.md")
        self.simplifier_scp = load_prompt(directory / "simplifier_scp.md")
        self.simplifier_paste = load_prompt(directory / "simplifier_paste.md")
        self.content_check = load_prompt(directory / "content_check.md")
        self.grammar_check = load_prompt(directory / "grammar_check.md")
        self.fidelity_check = load_prompt(directory / "fidelity_check.md")
        self.translator = load_prompt(directory / "translator.md")
        self.coach = load_prompt(directory / "coach.md")

    def tags(self, source: str) -> list[str]:
        """Tags of the prompts a lesson uses.

        Args:
            source: Source of the lesson.

        Returns:
            One "name@version" per prompt.
        """
        if source == Source.SCP_JP:
            own = (self.curator_scp, self.simplifier_scp)
        elif source == Source.PASTE:
            own = (self.content_check, self.simplifier_paste)
        else:
            own = (self.curator, self.content_check, self.simplifier)
        shared = (self.grammar_check, self.fidelity_check, self.translator)
        return [p.tag for p in (*own, *shared)]
