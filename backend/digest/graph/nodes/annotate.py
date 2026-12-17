"""Annotate: tokens, furigana and the merged glossary (code only)."""

from __future__ import annotations

from digest.grading import common, furigana
from digest.grading.glossary import GlossaryWord, glossary_words, meaning_from_parts, word_parts
from digest.graph.deps import Deps
from digest.graph.nodes.translator import lesson_text
from digest.graph.state import LessonState, Translation
from digest.models import GlossaryItem, Sentence
from digest.text import split_sentences


def annotate(state: LessonState, deps: Deps) -> dict:
    """Build the sentences and the glossary.

    Args:
        state: Graph state.
        deps: Node dependencies.

    Returns:
        State update with the sentences and glossary.
    """
    text, topic_words = lesson_text(state)
    translation = Translation.model_validate(state["translation"])
    english = {s.index: s.en.strip() for s in translation.sentences}
    sentences = [
        Sentence(index=i, ja=ja, tokens=furigana.annotate(ja, deps.words), en=english[i])
        for i, ja in enumerate(split_sentences(text), 1)
    ]

    if "glossary_words" in state:
        wanted = [GlossaryWord(**w) for w in state["glossary_words"]]
    else:  # checkpointed before the translator stored them
        level, limit = state["target_level"], deps.settings.glossary_max_unlisted
        wanted = glossary_words(text, level, deps.words, topic_words, limit)
    in_context = {g.word: g.meaning.strip() for g in translation.glossary if g.meaning.strip()}
    missing = [w for w in wanted if w.word not in in_context]
    parts = {w.word: word_parts(w.word) for w in missing}
    # One pass over JMdict for the words and their parts.
    lookup = {w.word: w.reading for w in missing} | {
        p.word: p.reading for ps in parts.values() for p in ps
    }
    from_dictionary = common.lookup_meanings(deps.settings.downloads_dir, lookup) if lookup else {}
    glossary = []
    for w in wanted:
        meaning, source = _meaning(w.word, in_context, from_dictionary, parts.get(w.word, []))
        if meaning is None:
            deps.progress(f"annotate: no meaning found for {w.word}, kept with its reading only")
        glossary.append(
            GlossaryItem(
                word=w.word,
                reading=w.reading,
                level=w.level,
                meaning=meaning,
                meaning_source=source,
            )
        )
    deps.progress(f"annotate: {len(sentences)} sentences, {len(glossary)} glossary entries")
    return {
        "sentences": [s.model_dump(mode="json") for s in sentences],
        "glossary": [g.model_dump(mode="json") for g in glossary],
    }


def _meaning(
    word: str,
    in_context: dict[str, str],
    from_dictionary: dict[str, str],
    parts: list[GlossaryWord],
) -> tuple[str | None, str | None]:
    """Meaning of a glossary word and where it came from: the translator, JMdict, or JMdict
    for its parts. (None, None) if there is none."""
    if word in in_context:
        return in_context[word], "llm"
    if word in from_dictionary:
        return from_dictionary[word], "jmdict"
    from_parts = meaning_from_parts(parts, from_dictionary)
    return (from_parts, "jmdict_parts") if from_parts else (None, None)
