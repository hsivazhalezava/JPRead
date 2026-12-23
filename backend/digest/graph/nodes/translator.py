"""Translator: English per sentence, glossary meanings and grammar notes in one call (LLM, main)."""

from __future__ import annotations

from dataclasses import asdict

from digest.grading.glossary import glossary_words
from digest.grading.grammar import is_known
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
        text, state["target_level"], deps.words, topic_words, deps.settings.glossary_max_unlisted
    )
    system, user = deps.prompts.translator.render(
        level=state["target_level"],
        published_on=state["article"].get("published_on") or "unknown",
        sentences="\n".join(f"{i}. {fence(s)}" for i, s in enumerate(sentences, 1)),
        words="\n".join(w.word for w in glossary) or "(none)",
        terms_block=terms_block(text, deps.terms(state)),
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
    deps.progress(
        f"translator: {len(sentences)} sentences, {len(glossary)} glossary words, "
        f"{len(out.grammar_notes)} grammar notes"
    )
    return {
        "translation": out.model_dump(mode="json"),
        "glossary_words": [asdict(w) for w in glossary],
        "repairs_used": state.get("repairs_used", 0) + result.repairs_used,
    }
