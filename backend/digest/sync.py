"""Bring saved lessons up to date with what code works out from their text, without a model."""

from __future__ import annotations

import logging
import sqlite3
from collections import Counter
from collections.abc import Iterator
from dataclasses import dataclass, field

from digest import db_lessons
from digest.grading import furigana
from digest.grading.wordlist import WordList
from digest.models import GlossaryItem, Lesson, LessonToken

log = logging.getLogger(__name__)


@dataclass(frozen=True)
class SyncResult:
    lesson_id: str
    changes: Counter[str] = field(default_factory=Counter)  # number of changes by field
    error: str | None = None  # why the lesson was left as it was


def _token_changes(old: list[LessonToken], new: list[LessonToken]) -> Counter[str]:
    """Changed fields of the words of one sentence. A sentence that is now split into other words
    counts once, as "split", because its words cannot be compared one by one."""
    if [t.surface for t in old] != [t.surface for t in new]:
        return Counter(split=1)
    return Counter(
        name
        for a, b in zip(old, new, strict=True)
        for name in LessonToken.model_fields
        if getattr(a, name) != getattr(b, name)
    )


def _sync_glossary_item(item: GlossaryItem, tokens: list[LessonToken]) -> GlossaryItem:
    """The entry with the reading and level of its word in the text. The word can be there with
    several readings, so the one that the entry has goes first."""
    same_word = [t for t in tokens if t.dictionary_form == item.word]
    same_reading = [t for t in same_word if t.reading == item.reading]
    token = next(iter(same_reading or same_word), None)
    if token is None:
        return item
    return item.model_copy(update={"reading": token.reading, "level": token.level})


def sync_lesson(lesson: Lesson, words: WordList) -> tuple[Lesson, Counter[str]]:
    """Work out the words of a lesson again, and the readings and levels of its glossary.

    Args:
        lesson: Saved lesson. It is not changed.
        words: Word list.

    Returns:
        The updated lesson, and the number of changes by field.
    """
    updated = lesson.model_copy(deep=True)
    changes: Counter[str] = Counter()
    examples = [e for note in updated.grammar_notes for e in note.examples]
    for text in [*updated.sentences, *examples]:
        tokens = furigana.annotate(text.ja, words)
        changes += _token_changes(text.tokens, tokens)
        text.tokens = tokens

    in_text = [t for s in updated.sentences for t in s.tokens]
    glossary = [_sync_glossary_item(item, in_text) for item in updated.glossary]
    changed_items = sum(a != b for a, b in zip(updated.glossary, glossary, strict=True))
    if changed_items:
        changes["glossary"] = changed_items
    updated.glossary = glossary
    return updated, changes


def sync_lessons(
    conn: sqlite3.Connection, words: WordList, *, dry_run: bool = False
) -> Iterator[SyncResult]:
    """Sync all saved lessons except Tadoku books, which have no words. Saves those that changed.

    Args:
        conn: Database connection.
        words: Word list.
        dry_run: Save nothing.

    Yields:
        The result of each lesson, oldest first. A lesson that fails does not stop the others.
    """
    for lesson_id in db_lessons.lesson_ids(conn):
        try:
            lesson = db_lessons.get_lesson(conn, lesson_id)
            if lesson is None or lesson.book is not None:
                continue
            updated, changes = sync_lesson(lesson, words)
            if changes and not dry_run:
                still_exists = db_lessons.update_lesson(conn, updated)
                if not still_exists:
                    continue  # deleted in the app after this loop read it, so nothing to report
        except Exception as e:
            log.exception("Sync of lesson %s failed", lesson_id)
            yield SyncResult(lesson_id, error=f"{type(e).__name__}: {e}")
        else:
            yield SyncResult(lesson_id, changes)
