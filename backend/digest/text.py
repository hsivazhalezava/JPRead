"""Length, sentence and part splitting rules (SPEC section 3)."""

from __future__ import annotations

import re

_SENTENCE_END = "。！？!?"
_OPEN = "「『（(【"
_CLOSE = "」』）)】"


def char_count(text: str) -> int:
    """Japanese characters, excluding whitespace.

    Args:
        text: Text to count.

    Returns:
        Number of non-whitespace characters.
    """
    return sum(1 for ch in text if not ch.isspace())


def length_ratio(draft: str, source: str) -> float:
    """Length of a draft relative to its source.

    Args:
        draft: Adapted text.
        source: Original text.

    Returns:
        Draft characters divided by source characters, or 0.0 for an empty source.
    """
    n = char_count(source)
    return char_count(draft) / n if n else 0.0


def split_sentences(text: str) -> list[str]:
    """Split at 。！？ outside brackets and at line breaks. Closing brackets stay attached.

    Args:
        text: Text to split.

    Returns:
        Non-empty sentences.
    """
    sentences: list[str] = []
    for paragraph in re.split(r"\n+", text):
        buf: list[str] = []
        depth = 0
        chars = paragraph.strip()
        for i, ch in enumerate(chars):
            buf.append(ch)
            if ch in _OPEN:
                depth += 1
            elif ch in _CLOSE:
                depth = max(0, depth - 1)
            if ch in _SENTENCE_END and depth == 0:
                nxt = chars[i + 1] if i + 1 < len(chars) else ""
                if nxt in _SENTENCE_END:  # keep runs like 「！？」 together
                    continue
                sentences.append("".join(buf).strip())
                buf = []
        if "".join(buf).strip():
            sentences.append("".join(buf).strip())
    return [s for s in sentences if s]


def split_parts(text: str, target_chars: int) -> list[str]:
    """Split at paragraph boundaries into parts of about target_chars source characters.

    The number of parts is chosen first, then paragraphs are filled towards an even size,
    so the last part is not a tiny remainder. A single long paragraph is never cut.

    Args:
        text: Text with paragraphs separated by blank lines.
        target_chars: Wanted characters per part.

    Returns:
        The parts.
    """
    paragraphs = [p.strip() for p in re.split(r"\n\s*\n", text) if p.strip()]
    total = sum(char_count(p) for p in paragraphs)
    n_parts = max(1, round(total / target_chars))
    if n_parts == 1 or len(paragraphs) == 1:
        return ["\n\n".join(paragraphs)]
    goal = total / n_parts
    parts: list[list[str]] = [[]]
    size = 0
    for i, p in enumerate(paragraphs):
        c = char_count(p)
        remaining_paragraphs = len(paragraphs) - i
        remaining_parts = n_parts - len(parts)
        if (
            parts[-1]
            and remaining_parts > 0
            and remaining_paragraphs > remaining_parts - 1
            and size + c / 2 > goal
        ):
            parts.append([])
            size = 0
        parts[-1].append(p)
        size += c
    return ["\n\n".join(ps) for ps in parts]
