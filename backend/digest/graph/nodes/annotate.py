"""Annotate: tokens, furigana, the merged glossary and the grammar examples (code only)."""

from __future__ import annotations

from digest.grading import furigana, jmdict
from digest.grading.examples import example_problem
from digest.grading.glossary import GlossaryWord, glossary_words, pick_meaning, word_parts
from digest.graph.deps import Deps
from digest.graph.nodes.translator import lesson_text
from digest.graph.state import LessonState, Translation
from digest.models import GlossaryItem, GrammarNote, LessonExample, LessonGrammarNote, Sentence
from digest.text import show_readings, split_sentences, spoken_readings

MAX_EXAMPLES = 2  # per grammar note


def _spoken(state: LessonState) -> dict[str, str]:
    """What to say for the sentences of an unadapted text that have ruby readings."""
    if state.get("chosen_draft") is not None:
        return {}
    marked = split_sentences(state.get("marked_text", ""))
    return {show_readings(s): spoken_readings(s) for s in marked if spoken_readings(s) != s}


def _with_examples(
    note: GrammarNote, sentences: list[str], state: LessonState, deps: Deps
) -> LessonGrammarNote:
    """The note with the first examples that pass the checks, and their furigana."""
    kept: list[LessonExample] = []
    for example in note.examples:
        if len(kept) == MAX_EXAMPLES:
            break
        problem = example_problem(
            example, note.pattern, state["target_level"], deps.words, sentences
        )
        if problem:
            deps.progress(f"annotate: dropped an example of {note.pattern}, {problem}")
            continue
        tokens = furigana.annotate(example.ja, deps.words)
        kept.append(LessonExample(**example.model_dump(), tokens=tokens))
    return LessonGrammarNote(**note.model_dump(exclude={"examples"}), examples=kept)


def annotate(state: LessonState, deps: Deps) -> dict:
    """Build the sentences, the glossary and the examples of the grammar notes.

    Args:
        state: Graph state.
        deps: Node dependencies.

    Returns:
        State update with the sentences, glossary and grammar notes.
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
    from_dictionary = jmdict.lookup_meanings(deps.settings.downloads_dir, lookup) if lookup else {}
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
    ja = [s.ja for s in sentences]
    notes = [_with_examples(n, ja, state, deps) for n in translation.grammar_notes]
    deps.progress(
        f"annotate: {len(sentences)} sentences, {len(glossary)} glossary entries, "
        f"{sum(len(n.examples) for n in notes)} grammar examples"
    )
    return {
        "sentences": [s.model_dump(mode="json") for s in sentences],
        "glossary": [g.model_dump(mode="json") for g in glossary],
        "grammar_notes": [n.model_dump(mode="json") for n in notes],
    }
