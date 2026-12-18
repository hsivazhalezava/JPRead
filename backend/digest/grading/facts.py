"""Fact guardrail: numbers and names of a draft must come from the source (D24).

Code only. The model's fidelity check cannot overrule it, so its rules stay narrow: a value or
name that does not appear in the source at all. Topic words are checked by the grader.
"""

from __future__ import annotations

import unicodedata
from datetime import date

from pydantic import BaseModel

from digest.grading.numbers import malformed_numbers, misread_number, unsupported_numbers
from digest.grading.tokeniser import tokenize


class FactReport(BaseModel):
    draft: int  # number of the draft, from 1
    passed: bool
    numbers: list[str]  # in the draft, not in the source or not a well-formed number
    names: list[str]
    problems: list[str]  # human-readable, fed back to the simplifier


def unknown_names(draft: str, source: str) -> list[str]:
    """Names in the draft that the source does not contain.

    A name is a proper noun, or a katakana word Sudachi does not know (mostly foreign names).
    A shortened name passes when the source holds it: 岸田 for 岸田文雄. Numbers that Sudachi
    takes for names are left to the number check.

    Args:
        draft: Adapted text, NFKC normalised.
        source: Title and text of the source, NFKC normalised.

    Returns:
        The names as written in the draft, without repeats.
    """
    found: list[str] = []
    for t in tokenize(draft):
        name = (t.pos[1] == "固有名詞" and not misread_number(t)) or t.is_unknown_katakana
        if name and t.surface not in source and t.surface not in found:
            found.append(t.surface)
    return found


def check_facts(
    draft: str,
    *,
    draft_number: int,
    source: str,
    title: str,
    published_on: date | None,
) -> FactReport:
    """Check that the draft's numbers and names appear in the source.

    Args:
        draft: Adapted text.
        draft_number: Number of the draft, from 1.
        source: Source part.
        title: Article title. It can hold a name or number the body does not repeat.
        published_on: Publication date, which the simplifier uses to complete dates.

    Returns:
        The report. passed is True when nothing is missing from the source.
    """
    text = unicodedata.normalize("NFKC", draft)
    original = unicodedata.normalize("NFKC", f"{title}\n{source}")
    malformed = malformed_numbers(text, original)
    numbers = unsupported_numbers(text, original, published_on)
    names = unknown_names(text, original)
    problems = [
        f"The number {n} is not in the source. Use the number the source gives, or leave it out."
        for n in numbers
    ]
    problems += [
        f"{n} is not a correct number: it mixes two ways of writing. Write it in digits (2018) "
        "or the way the source does."
        for n in malformed
    ]
    problems += [
        f"The name {n} is not in the source. Write names exactly as the source does and add "
        "no others."
        for n in names
    ]
    return FactReport(
        draft=draft_number,
        passed=not problems,
        numbers=numbers + malformed,
        names=names,
        problems=problems,
    )
