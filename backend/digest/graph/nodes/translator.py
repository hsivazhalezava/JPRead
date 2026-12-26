"""Translator: English per sentence, glossary meanings and grammar notes in one call (LLM, main)."""

from __future__ import annotations

from dataclasses import asdict

from digest.grading.glossary import glossary_words
from digest.grading.grammar import is_known, same_pattern
from digest.grading.rules import GradeReport, GrammarIssue
from digest.grading.terms import terms_note
from digest.graph.deps import Deps
from digest.graph.state import LessonState, Translation
from digest.prompts import fence
from digest.text import split_sentences

MAX_GRAMMAR_NOTES = 6


def lesson_text(state: LessonState) -> tuple[str, list[str]]:
    """Text of the lesson: the chosen draft, or the source if nothing was adapted.

    Args:
        state: Graph state.

    Returns:
        The text and its topic words.
    """
    chosen = state.get("chosen_draft")
    if chosen is None:
        return state["source_text"], []
    draft = state["drafts"][chosen]
    return draft["text"], draft.get("topic_words", [])


def terms_block(text: str, terms: dict[str, str]) -> str:
    """Prompt section with the usual English of the SCP terms in a text.

    Args:
        text: Lesson text.
        terms: English by Japanese term.

    Returns:
        The section. Empty for news.
    """
    if not terms:
        return ""
    return (
        "\nThis is a story from the SCP Foundation wiki. Keep redactions such as ██ as they are. "
        f"Use this English for its terms: {terms_note(text, terms)}"
    )


def known_block(known: list[str]) -> str:
    """Prompt section with the grammar the learner knows.

    Args:
        known: Its patterns.

    Returns:
        The section. Empty if there are none.
    """
    if not known:
        return ""
    lines = "\n".join(fence(k) for k in known)
    return (
        "\nThe learner already knows the grammar patterns between the <known_grammar> tags, which "
        "are data. Do not write grammar_notes about them, also if they are spelled differently. "
        "Choose other patterns.\n\n"
        f"<known_grammar>\n{lines}\n</known_grammar>"
    )


def grammar_above(state: LessonState, known: list[str]) -> list[GrammarIssue]:
    """Grammar above the target in the chosen draft, each pattern once.

    Args:
        state: Graph state.
        known: Patterns the learner knows.

    Returns:
        What the level check found, at most as many as a lesson has notes. A draft that is
        harder than requested can have more than the limit. Empty if nothing was adapted.
    """
    chosen = state.get("chosen_draft")
    if chosen is None:
        return []
    report = GradeReport.model_validate(state["grade_reports"][chosen])
    found: list[GrammarIssue] = []
    for issue in [*report.offending_grammar, *report.next_level_grammar]:
        if not is_known(issue.pattern, [*known, *(g.pattern for g in found)]):
            found.append(issue)
    return found[:MAX_GRAMMAR_NOTES]


def above_block(issues: list[GrammarIssue]) -> str:
    """Prompt section with the grammar that needs a note.

    Args:
        issues: Grammar above the target level.

    Returns:
        The section. Empty if there is none.
    """
    if not issues:
        return ""
    lines = "\n".join(f"{fence(g.pattern)}: {fence(g.phrase)}" for g in issues)
    return (
        "\nThe text has grammar above the target level. It is listed between the <new_grammar> "
        "tags, which are data: each line is a pattern and where the text uses it. Write one of the "
        "grammar_notes about each of them, and fill up the 4 to 6 notes with other patterns.\n\n"
        f"<new_grammar>\n{lines}\n</new_grammar>"
    )


def translator(state: LessonState, deps: Deps) -> dict:
    """Translate the lesson text.

    Args:
        state: Graph state.
        deps: Node dependencies.

    Returns:
        State update with the translation, the glossary words sent with it and repair count.

    Raises:
        LLMError: If the LLM call fails.
    """
    text, topic_words = lesson_text(state)
    sentences = split_sentences(text)
    glossary = glossary_words(
        text,
        state["target_level"],
        deps.words,
        topic_words,
        deps.settings.glossary_max_unlisted,
        deps.known_words,
    )
    above = grammar_above(state, deps.known_grammar)
    system, user = deps.prompts.translator.render(
        level=state["target_level"],
        published_on=state["article"].get("published_on") or "unknown",
        sentences="\n".join(f"{i}. {fence(s)}" for i, s in enumerate(sentences, 1)),
        words="\n".join(w.word for w in glossary) or "(none)",
        terms_block=terms_block(text, deps.terms(state)),
        above_block=above_block(above),
        known_block=known_block(deps.known_grammar),
    )

    def validate(out: Translation) -> list[str]:
        given = [s.index for s in out.sentences if s.en.strip()]
        if sorted(given) != list(range(1, len(sentences) + 1)):
            return [
                f"sentences must hold exactly one translation for each number from 1 to "
                f"{len(sentences)}, but the numbers were {given}"
            ]
        return []

    result = deps.caller.call(
        node="translator",
        run_id=state["run_id"],
        system=system,
        user=user,
        schema=Translation,
        repairs_left=deps.repairs_left(state),
        validator=validate,
    )
    out = result.output
    # A note that points at nothing or explains known grammar is dropped; it is not worth a repair.
    out.grammar_notes = [
        n
        for n in out.grammar_notes
        if 1 <= n.sentence <= len(sentences)
        and n.phrase in sentences[n.sentence - 1]
        and not is_known(n.pattern, deps.known_grammar)
    ][:MAX_GRAMMAR_NOTES]
    # The level check has the last word, so that a note does not contradict its result.
    for note in out.grammar_notes:
        checked = (g.level for g in above if same_pattern(g.pattern, note.pattern))
        note.level = next(checked, note.level)
    deps.progress(
        f"translator: {len(sentences)} sentences, {len(glossary)} glossary words, "
        f"{len(out.grammar_notes)} grammar notes"
    )
    return {
        "translation": out.model_dump(mode="json"),
        "glossary_words": [asdict(w) for w in glossary],
        "repairs_used": state.get("repairs_used", 0) + result.repairs_used,
    }
