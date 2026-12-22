"""Length, sentence and part splitting rules (docs/areas/level.md)."""

from __future__ import annotations

import re

_SENTENCE_END = "。！？!?"
_OPEN = "「『（(【"
_CLOSE = "」』）)】"
# A word with its ruby reading: \（地球|あたま\）. The escape tells the brackets from the author's.
_RUBY = re.compile(r"\\（([^|]*?)\|(.*?)\\）", re.S)
_KANA = re.compile(r"(?=.*[ぁ-ゖァ-ヺ])[ぁ-ゖァ-ヺー・\s]+")


def escaped_ruby(word: str, reading: str) -> str:
    """A word with its ruby reading, as it is stored in an article.

    Args:
        word: The word. Empty if it cannot be told where it starts.
        reading: Its reading.

    Returns:
        Both in escaped brackets.
    """
    return f"\\（{word}|{reading}\\）"


def show_readings(text: str) -> str:
    """Text to read, with each ruby reading in plain brackets after its word: 地球（あたま）.

    Args:
        text: Text of an article.

    Returns:
        The text without escapes.
    """
    return _RUBY.sub(r"\1（\2）", text)


def spoken_readings(text: str) -> str:
    """Text to speak: a word with a kana reading is said as the author reads it.

    A reading in other characters is more of a note, so the word is said as written.

    Args:
        text: Text of an article.

    Returns:
        The text with each word once. Brackets that the author wrote stay.
    """
    return _RUBY.sub(lambda m: m[2] if m[1] and _KANA.fullmatch(m[2]) else m[1], text)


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


def _cut(paragraph: str, max_chars: int) -> list[str]:
    """Pieces of a long paragraph, cut at line breaks, or between sentences in a long line.

    A single long sentence stays whole.
    """
    pieces: list[str] = []
    size = 0
    for line in paragraph.split("\n"):
        units = [line] if char_count(line) <= max_chars else split_sentences(line)
        for i, unit in enumerate(units):
            n = char_count(unit)
            if pieces and size + n <= max_chars:
                pieces[-1] += ("" if i else "\n") + unit
                size += n
            else:
                pieces.append(unit)
                size = n
    return pieces


def split_parts(text: str, target_chars: int) -> list[str]:
    """Split at paragraph boundaries into parts of about target_chars source characters.

    The number of parts is chosen first, then paragraphs are filled towards an even size,
    so the last part is not a tiny remainder. A paragraph that would need more than one part
    is cut into smaller ones first.

    Args:
        text: Text with paragraphs separated by blank lines.
        target_chars: Wanted characters per part.

    Returns:
        The parts.
    """
    paragraphs = [
        piece
        for p in re.split(r"\n\s*\n", text)
        if p.strip()
        for piece in (
            [p.strip()]
            if round(char_count(p) / target_chars) <= 1
            else _cut(p.strip(), target_chars // 2)
        )
    ]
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
