"""Annotate: tokens, furigana and the merged glossary (code only)."""

from __future__ import annotations

from digest.grading import common, furigana
from digest.grading.glossary import GlossaryWord, glossary_words, pick_meaning, word_parts
from digest.graph.deps import Deps
from digest.graph.nodes.translator import lesson_text
from digest.graph.state import LessonState, Translation
from digest.models import GlossaryItem, Sentence
from digest.text import show_readings, split_sentences, spoken_readings


def _spoken(state: LessonState) -> dict[str, str]:
    """What to say for the sentences of an unadapted text that have ruby readings."""
    if state.get("chosen_draft") is not None:
        return {}
    marked = split_sentences(state.get("marked_text", ""))
    return {show_readings(s): spoken_readings(s) for s in marked if spoken_readings(s) != s}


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
    spoken = _spoken(state)
    sentences = [
        Sentence(
            index=i,
            ja=ja,
            spoken=spoken.get(ja) or None,
            tokens=furigana.annotate(ja, deps.words),
            en=english[i],
        )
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
        if w.word in in_context:
            meaning, source = in_context[w.word], "llm"
        else:
            meaning, source = pick_meaning(w.word, parts[w.word], from_dictionary)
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
