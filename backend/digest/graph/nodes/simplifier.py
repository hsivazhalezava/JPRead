"""Simplifier: adapt the part to the level and length (LLM, main).

On a retry it gets the previous draft and the exact problems the grader or fidelity checker found.
"""

from __future__ import annotations

from digest.grading.dates import date_notes
from digest.grading.levels import length_band, length_range
from digest.grading.rules import (
    MAX_TOPIC_WORDS,
    known_hard_words,
    unknown_topic_words,
    word_stats,
)
from digest.grading.terms import terms_note
from digest.graph.deps import Deps
from digest.graph.state import LessonState, SimplifiedText, is_story, published_on
from digest.models import Source
from digest.prompts import Prompt, Prompts, fence
from digest.text import char_count, length_ratio, split_sentences


def retry_block(previous_draft: str, problems: list[str]) -> str:
    """Prompt section telling the model what was wrong with its previous draft.

    Args:
        previous_draft: Text of the last draft.
        problems: Problems found by the grader or the fidelity checker.

    Returns:
        The section, with delimiter tags stripped from both inputs.
    """
    lines = "\n".join(f"- {p}" for p in problems)
    return (
        "\nThis is a retry. Your previous draft is below, with the problems the checker found. "
        "Fix every problem and keep everything else that was right.\n\n"
        f"<previous_draft>\n{fence(previous_draft)}\n</previous_draft>\n\n"
        f"<problems>\n{fence(lines)}\n</problems>"
    )


def known_block(words: list[str]) -> str:
    """Prompt section with the hard words of the source that the learner knows.

    Args:
        words: Their dictionary forms.

    Returns:
        The section. Empty if there are none.
    """
    if not words:
        return ""
    lines = "\n".join(fence(w) for w in words)
    return (
        "\nThe source has the words between the <known_words> tags, which are data. The learner "
        "already knows them, so they do not count as hard, whatever the target level. When you "
        "rewrite a sentence that has one of them, keep that word: do not replace it with an easier "
        "one, do not explain it, and do not list it in topic_words.\n\n"
        f"<known_words>\n{lines}\n</known_words>\n"
    )


def _prompt(state: LessonState, prompts: Prompts) -> Prompt:
    if is_story(state):
        return prompts.simplifier_scp
    if state["article"].get("source") == Source.PASTE:
        return prompts.simplifier_paste  # may be anything, such as a diary
    return prompts.simplifier


def simplifier(state: LessonState, deps: Deps) -> dict:
    """Write the next draft.

    Args:
        state: Graph state.
        deps: Node dependencies.

    Returns:
        State update with the drafts and repair count.

    Raises:
        LLMError: If the LLM call fails.
    """
    level = state["target_level"]
    source = state["source_text"]
    article = state["article"]
    drafts = list(state.get("drafts", []))
    reports = state.get("grade_reports", [])

    n = char_count(source)
    shortest, longest = length_range(length_band(level, n, deps.settings.full_length_chars), n)
    block = ""
    if drafts and reports:
        problems = list(reports[-1]["problems"])
        for r in [*state.get("fact_reports", []), *state.get("fidelity_reports", [])]:
            if r["draft"] == len(drafts):
                problems += r["problems"]
        if reports[-1].get("length_note"):
            problems.append(
                f"If you can without making the text harder: {reports[-1]['length_note']}"
            )
        block = retry_block(drafts[-1]["text"], problems)
        deps.progress(
            f"simplifier: draft {len(drafts) + 1}, retrying with: " + " | ".join(problems)
        )
    else:
        deps.progress(f"simplifier: draft 1 at {level}")

    terms = deps.terms(state)
    known = known_hard_words(word_stats(source, deps.words, terms, deps.known_words), level)
    system, user = _prompt(state, deps.prompts).render(
        level=level,
        length_min=shortest,
        length_max=longest,
        source_chars=n,
        source_sentences=len(split_sentences(source)),
        published_on=article.get("published_on") or "unknown",
        relative_dates=date_notes(f"{article['title']}\n{source}", published_on(state)),
        terms=terms_note(source, terms),
        title=fence(article["title"]),
        source_text=fence(source),
        known_block=known_block([w.word for w in known]),
        retry_block=block,
    )

    def validate(out: SimplifiedText) -> list[str]:
        errors = []
        if char_count(out.text) < 20:
            errors.append("text is empty or far too short")
        if len(unknown_topic_words(out.topic_words, deps.known_words)) > MAX_TOPIC_WORDS:
            errors.append(f"at most {MAX_TOPIC_WORDS} topic_words are allowed")
        return errors

    result = deps.caller.call(
        node="simplifier",
        run_id=state["run_id"],
        system=system,
        user=user,
        schema=SimplifiedText,
        repairs_left=deps.repairs_left(state),
        validator=validate,
    )
    out = result.output
    text = out.text.strip()
    drafts.append(
        {
            "index": len(drafts) + 1,
            "text": text,
            "sentences": split_sentences(text),
            "length_ratio": round(length_ratio(text, source), 4),
            "topic_words": out.topic_words,
        }
    )
    return {"drafts": drafts, "repairs_used": state.get("repairs_used", 0) + result.repairs_used}
