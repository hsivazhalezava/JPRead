"""Code stage of the level grader (docs/areas/level.md).

Thresholds are starting points, to be tuned with the evaluation set.
"""

from __future__ import annotations

import re
import unicodedata
from collections import Counter
from collections.abc import Iterable, Iterator, Sequence
from dataclasses import dataclass, field, replace
from typing import Literal

from pydantic import BaseModel, Field

from digest.grading.known import NONE_KNOWN, KnownWords
from digest.grading.levels import (
    LENGTH_TOLERANCE,
    LEVEL_NUM,
    LEVELS,
    length_band,
    length_range,
    steps_above,
)
from digest.grading.tokeniser import Token, tokenize
from digest.grading.wordlist import WordList, kanji_in
from digest.text import char_count, length_ratio, split_sentences

MIN_COVERAGE = 0.82
MAX_TOPIC_WORDS = 3
# Characters per sentence without punctuation. Guesses, warning only (docs/areas/level.md D14).
MAX_SENTENCE_CHARS = {"N4": 50, "N3": 70, "N2": 90}


class OffendingWord(BaseModel):
    word: str  # dictionary form
    surface: str
    level: str
    count: int
    reason: Literal["two_or_more_above", "next_level_over_limit"]


class HardWord(BaseModel):
    word: str  # dictionary form
    surface: str
    level: str
    steps: int  # levels above the target
    topic: bool  # kept on purpose, so it does not count against the limits


class KnownHardWord(BaseModel):
    word: str  # dictionary form
    surface: str
    level: str | None  # None if it is not in the JLPT list


class GrammarIssue(BaseModel):
    phrase: str = Field(description="Exact phrase copied from the draft")
    pattern: str = Field(description="Grammar pattern, e.g. 〜にもかかわらず")
    level: Literal["N5", "N4", "N3", "N2", "N1"]
    suggestion: str = Field(description="Simpler way to say it at the target level")


def _percent(value: float) -> int:
    """Ratios are compared as the whole percentages shown in messages, so 81.6% passes 82%."""
    return round(value * 100)


class GradeReport(BaseModel):
    passed: bool
    stage: Literal["code", "llm"]
    estimated_level: str | None
    coverage: float
    length_ratio: float
    length_band: tuple[float, float]
    # Distinct content words without a JLPT level. Topic words are not counted.
    unlisted_share: float = 0.0
    max_unlisted_share: float = 1.0
    next_level_words: list[str] = Field(default_factory=list)
    # Every listed word above the target, also those within the limits.
    words_above: list[HardWord] = Field(default_factory=list)
    # Above the target or unlisted, but known to the learner, so not a problem.
    known_words: list[KnownHardWord] = Field(default_factory=list)
    offending_words: list[OffendingWord] = Field(default_factory=list)
    offending_grammar: list[GrammarIssue] = Field(default_factory=list)
    # One level above the target and within stretch_grammar, so not a problem.
    next_level_grammar: list[GrammarIssue] = Field(default_factory=list)
    # Above the target but known to the learner, so not a problem.
    known_grammar: list[GrammarIssue] = Field(default_factory=list)
    unlisted_words: list[str] = Field(default_factory=list)
    hard_unlisted_words: list[str] = Field(default_factory=list)  # the LLM's opinion
    topic_words_used: list[str] = Field(default_factory=list)
    problems: list[str] = Field(default_factory=list)  # human-readable, fed back to the simplifier
    # Length never fails a draft (D23). Sent along when a draft goes back for other problems.
    length_note: str | None = None
    warnings: list[str] = Field(default_factory=list)  # reported only, never fail a draft

    @property
    def coverage_ok(self) -> bool:
        """Whether enough listed words are at or below the target.

        Returns:
            True at MIN_COVERAGE or more.
        """
        return _percent(self.coverage) >= _percent(MIN_COVERAGE)

    @property
    def unlisted_ok(self) -> bool:
        """Whether few enough words have no JLPT level.

        Returns:
            True at max_unlisted_share or less.
        """
        return _percent(self.unlisted_share) <= _percent(self.max_unlisted_share)

    @property
    def length_ok(self) -> bool:
        """Whether the length is in the band, with tolerance.

        Returns:
            True if it is.
        """
        low, high = self.length_band
        ratio = _percent(self.length_ratio)
        return _percent(low - LENGTH_TOLERANCE) <= ratio <= _percent(high + LENGTH_TOLERANCE)

    @property
    def too_hard(self) -> bool:
        """Whether the draft has level problems. Length does not count.

        Returns:
            True if vocabulary, coverage or grammar is above the target.
        """
        return bool(
            self.offending_words
            or self.offending_grammar
            or not self.coverage_ok
            or not self.unlisted_ok
        )

    @property
    def verdict(self) -> str:
        """Short result for messages.

        Returns:
            "passed" or "too hard", and "length off target" if it is.
        """
        level = "too hard" if self.too_hard else "passed"
        return level + ", length off target" * (not self.length_ok)


@dataclass
class WordStats:
    level_counts: Counter[str] = field(default_factory=Counter)  # known words count as easiest
    own_level_counts: Counter[str] = field(default_factory=Counter)  # known words as listed
    words_by_level: dict[str, dict[str, str]] = field(
        default_factory=dict
    )  # level -> {lemma: surface}
    word_counts: Counter[str] = field(default_factory=Counter)
    unlisted: dict[str, str] = field(default_factory=dict)  # lemma -> surface
    # Known words with their own level: (lemma, reading) -> (surface, level)
    known: dict[tuple[str, str], tuple[str, str | None]] = field(default_factory=dict)


def token_levels(tokens: Sequence[Token], words: WordList) -> Iterator[tuple[Token, str | None]]:
    """Look up the level of each content word.

    Args:
        tokens: Tokens of the text.
        words: Word list.

    Yields:
        Content tokens with their level, or None if unlisted.
    """
    for before, token, after in zip([None, *tokens], tokens, [*tokens[1:], None], strict=False):
        if not token.is_content_word:
            continue
        forms = (token.dictionary_form, token.normalized_form, token.surface)
        level = words.level_of(token.dictionary_form, token.reading, token.normalized_form)
        if level is None:
            level = words.affix_level(
                *forms,
                # Words like とき and まま attach to a whole phrase, not only to a noun.
                after_word="副詞可能" in token.pos
                or (before is not None and before.pos[0] in ("名詞", "接頭辞", "接尾辞")),
                before_word=after is not None and after.pos[0] == "名詞",
            )
        if level is None and token.parts:
            # Compound missing from the list: judge it by its hardest part, if all are listed.
            part_levels = [lvl for _, lvl in token_levels(token.parts, words)]
            if part_levels and None not in part_levels:
                level = min(part_levels, key=LEVEL_NUM.__getitem__)
        yield token, level


def graded_tokens(text: str, terms: Iterable[str] = ()) -> list[Token]:
    """Tokens of a text, with those inside a term turned into symbols, which have no level.

    Args:
        text: Japanese text.
        terms: Terms that are not graded.

    Returns:
        The tokens.
    """
    spans = [(m.start(), m.end()) for term in terms for m in re.finditer(re.escape(term), text)]
    out = []
    start = 0
    for token in tokenize(text):
        end = start + len(token.surface)
        in_term = any(a <= start and end <= b for a, b in spans)
        out.append(replace(token, pos=("記号", "一般")) if in_term else token)
        start = end
    return out


def word_stats(
    text: str, words: WordList, terms: Iterable[str] = (), known: KnownWords = NONE_KNOWN
) -> WordStats:
    """Look up the level of every content word.

    Args:
        text: Japanese text.
        words: Word list.
        terms: Terms that are not graded.
        known: Words the learner knows, which count as easy.

    Returns:
        Counts per level and the unlisted words.
    """
    stats = WordStats()
    for token, level in token_levels(graded_tokens(text, terms), words):
        lemma = token.dictionary_form
        if level is not None:
            stats.own_level_counts[level] += 1
        if known.covers(token):
            stats.known.setdefault((lemma, token.reading), (token.surface, level))
            level = LEVELS[0]
        if level is None:
            stats.unlisted.setdefault(lemma, token.surface)
            continue
        stats.level_counts[level] += 1
        stats.word_counts[lemma] += 1
        stats.words_by_level.setdefault(level, {}).setdefault(lemma, token.surface)
    return stats


def unknown_topic_words(topic_words: Iterable[str], known: KnownWords) -> list[str]:
    """The topic words that need a place among the MAX_TOPIC_WORDS. Known ones are easy anyway.

    Args:
        topic_words: Words the simplifier kept on purpose.
        known: Words the learner knows.

    Returns:
        The topic words without the known ones.
    """
    return [w for w in topic_words if not known.covers_text(w)]


def topic_forms(text: str, topic_words: list[str]) -> set[str]:
    """The topic words and the words they are made of: 臨床心理学者 also covers 臨床.

    The parts are read from the text, because Sudachi can split a word differently on its own.
    A phrase with particles is not a word, so its parts are not covered.

    Args:
        text: Text the words appear in.
        topic_words: Words kept on purpose.

    Returns:
        The words and the forms of their parts.
    """
    forms = set(topic_words)
    spans = [
        (m.start(), m.end())
        for word in topic_words
        if word
        for m in re.finditer(re.escape(word), text)
    ]
    inside: dict[tuple[int, int], list[Token]] = {span: [] for span in spans}
    start = 0
    for token in tokenize(text):
        end = start + len(token.surface)
        for span, tokens in inside.items():
            if span[0] <= start and end <= span[1]:
                tokens.append(token)
        start = end
    for tokens in inside.values():
        # A middle dot is part of a name: キャピタル・パートナーズ証券.
        if not any(
            t.pos[0] in ("助詞", "助動詞", "補助記号") and t.surface != "・" for t in tokens
        ):
            forms |= {form for t in tokens for form in (t.surface, t.dictionary_form)}
    return forms


def estimate_level(stats: WordStats) -> str | None:
    """Easiest level at which listed content words reach the coverage threshold. Known
    words count with their own level.

    Args:
        stats: Word statistics of the text.

    Returns:
        The level, or None if no word is listed.
    """
    total = sum(stats.own_level_counts.values())
    if not total:
        return None
    for level in LEVELS:
        covered = sum(
            n for lvl, n in stats.own_level_counts.items() if LEVEL_NUM[lvl] >= LEVEL_NUM[level]
        )
        if _percent(covered / total) >= _percent(MIN_COVERAGE):
            return level
    return LEVELS[-1]


def sentence_warnings(text: str, target: str) -> list[str]:
    """Warn about sentences over the length limit of the level.

    Args:
        text: Japanese text.
        target: Target level.

    Returns:
        One warning per long sentence. Empty for levels without a limit.
    """
    limit = MAX_SENTENCE_CHARS.get(target)
    if limit is None:
        return []
    out = []
    for sentence in split_sentences(text):
        n = sum(not (c.isspace() or unicodedata.category(c).startswith("P")) for c in sentence)
        if n > limit:
            out.append(f"Long sentence ({n} characters, over {limit}): {sentence}")
    return out


def kanji_warnings(
    text: str,
    target: str,
    words: WordList,
    exempt: set[str],
    terms: Iterable[str] = (),
    known: KnownWords = NONE_KNOWN,
) -> list[str]:
    """Warn about kanji two or more levels above the target.

    Args:
        text: Japanese text.
        target: Target level.
        words: Word list.
        exempt: Words whose kanji are not reported.
        terms: Terms that are not graded.
        known: Words the learner knows, whose kanji are not reported.

    Returns:
        A list with one warning, or empty.
    """
    hard: dict[str, str] = {}  # kanji -> level
    for token in graded_tokens(text, terms):
        if not token.is_content_word or {token.surface, token.dictionary_form} & exempt:
            continue
        if known.covers(token):
            continue
        for k in sorted(set(kanji_in(token.surface))):
            level = words.kanji_level(k)
            if level and steps_above(level, target) >= 2:
                hard[k] = level
    if not hard:
        return []
    listed = ", ".join(f"{k} ({level})" for k, level in hard.items())
    return [f"Kanji two or more levels above {target}: {listed}"]


def topic_warnings(not_in_source: list[str]) -> list[str]:
    """Warning for topic words the source does not use.

    Args:
        not_in_source: Declared topic words that are not in the source.

    Returns:
        One warning, or none.
    """
    if not not_in_source:
        return []
    return ["Topic words not in the source, graded like other words: " + ", ".join(not_in_source)]


def _words_by_distance(
    stats: WordStats, target: str
) -> tuple[dict[str, str], dict[str, tuple[str, str]]]:
    """Words one level above the target, as lemma -> surface, and the harder ones, as
    lemma -> (surface, level)."""
    next_level: dict[str, str] = {}
    too_hard: dict[str, tuple[str, str]] = {}
    for lvl, lemmas in stats.words_by_level.items():
        steps = steps_above(lvl, target)
        if steps == 1:
            next_level |= lemmas
        elif steps >= 2:
            too_hard |= {lemma: (surface, lvl) for lemma, surface in lemmas.items()}
    return next_level, too_hard


def _words_above(stats: WordStats, target: str, topic: list[str]) -> list[HardWord]:
    return [
        HardWord(
            word=lemma,
            surface=surface,
            level=lvl,
            steps=steps_above(lvl, target),
            topic=lemma in topic,
        )
        for lvl in reversed(LEVELS)  # hardest first
        if steps_above(lvl, target) > 0
        for lemma, surface in sorted(stats.words_by_level.get(lvl, {}).items())
    ]


def known_hard_words(stats: WordStats, target: str) -> list[KnownHardWord]:
    """Known words that would otherwise count as above the target or unlisted.

    Args:
        stats: Word statistics of the text.
        target: Target level.

    Returns:
        Each word once, in the order they appear.
    """
    return [
        KnownHardWord(word=lemma, surface=surface, level=level)
        for (lemma, _), (surface, level) in stats.known.items()
        if level is None or steps_above(level, target) > 0
    ]


def _over_hard_limit(
    too_hard: dict[str, tuple[str, str]], stats: WordStats, target: str, limit: int
) -> tuple[list[OffendingWord], list[str]]:
    """Words over the limit for two or more levels above the target, and the problem."""
    if len(too_hard) <= limit:
        return [], []
    ordered = sorted(too_hard.items())
    offending = [
        OffendingWord(
            word=lemma,
            surface=surface,
            level=lvl,
            count=stats.word_counts[lemma],
            reason="two_or_more_above",
        )
        for lemma, (surface, lvl) in ordered[limit:]
    ]
    problem = (
        f"Too many words two or more levels above {target}: {len(too_hard)} distinct, "
        f"at most {limit} allowed. Replace at least {len(too_hard) - limit} of: "
        + ", ".join(f"{surface} ({lvl})" for _, (surface, lvl) in ordered)
    )
    return offending, [problem]


def _over_stretch_limit(
    next_level: dict[str, str], stats: WordStats, target: str, limit: int
) -> tuple[list[OffendingWord], list[str]]:
    """Words over the limit for one level above the target, and the problem."""
    if len(next_level) <= limit:
        return [], []
    ordered = sorted(next_level.items())
    level = next(lvl for lvl in LEVELS if steps_above(lvl, target) == 1)
    offending = [
        OffendingWord(
            word=lemma,
            surface=surface,
            level=level,
            count=stats.word_counts[lemma],
            reason="next_level_over_limit",
        )
        for lemma, surface in ordered[limit:]
    ]
    problem = (
        f"Too many words from the next level up: {len(next_level)} distinct, "
        f"at most {limit} allowed. Replace at least {len(next_level) - limit} of: "
        + ", ".join(surface for _, surface in ordered)
    )
    return offending, [problem]


def _coverage_problems(report: GradeReport, target: str) -> list[str]:
    if report.coverage_ok:
        return []
    return [
        f"Only {report.coverage:.0%} of listed content words are at or below {target}; "
        f"at least {MIN_COVERAGE:.0%} is required."
    ]


def _unlisted_problems(report: GradeReport, unlisted: int, distinct: int) -> list[str]:
    if report.unlisted_ok:
        return []
    allowed = report.max_unlisted_share
    needed = next(
        n
        for n in range(1, unlisted + 1)
        if _percent((unlisted - n) / distinct) <= _percent(allowed)
    )
    return [
        f"Too many words that are not in the JLPT lists: {report.unlisted_share:.0%} of "
        f"different words, at most {allowed:.0%} allowed. Replace at least {needed} "
        "of the words below, the hardest ones, and leave the rest. Do not replace names or "
        "words the story is about: " + ", ".join(report.unlisted_words)
    ]


def _length_note(draft: str, source: str, band: tuple[float, float]) -> str:
    """What to do about the length, in characters: the model cannot do much with a percentage.
    Not a problem (D23)."""
    chars = char_count(draft)
    shortest, longest = length_range(band, char_count(source))
    size = f"{chars} characters, but it must have {shortest} to {longest}"
    if chars < shortest:
        return (
            f"Too short: the text has {size}. Add at least {shortest - chars} characters: "
            "put back facts from the source that you left out, in easy words."
        )
    return (
        f"Too long: the text has {size}. Remove at least {chars - longest} characters "
        "of minor detail."
    )


def grade_code(
    draft: str,
    source: str,
    target: str,
    words: WordList,
    *,
    stretch_words: int,
    hard_words: int = 0,
    max_unlisted_share: float = 1.0,
    full_length_chars: int = 0,
    topic_words: list[str] | None = None,
    terms: Iterable[str] = (),
    known: KnownWords = NONE_KNOWN,
) -> GradeReport:
    """Grade a draft without an LLM.

    Args:
        draft: Adapted text.
        source: Original text, for the length check.
        target: Target level. Must have a length band.
        words: Word list.
        stretch_words: Distinct words allowed one level above target.
        hard_words: Distinct words allowed two or more levels above target.
        max_unlisted_share: Share of distinct content words that may have no JLPT level.
        full_length_chars: Sources up to this length are not shortened.
        topic_words: Hard or unlisted words exempt from the limits, with the words they are
            made of. Only the first MAX_TOPIC_WORDS count, and only those the source uses: one
            the simplifier brought in is graded like any other word, with a warning.
        terms: Recurring terms of the source (data/scp_terms.yaml), which are not graded.
        known: Words the learner knows, which count as easy. The estimated level ignores them.

    Returns:
        The report. passed is True when there are no problems.

    Raises:
        KeyError: If the target level has no length band.
    """
    stats = word_stats(draft, words, terms, known)
    total = sum(stats.level_counts.values())
    at_or_below = sum(n for lvl, n in stats.level_counts.items() if steps_above(lvl, target) <= 0)
    coverage = at_or_below / total if total else 1.0

    next_level, too_hard = _words_by_distance(stats, target)
    declared = unknown_topic_words(topic_words or [], known)[:MAX_TOPIC_WORDS]
    original = unicodedata.normalize("NFKC", source)
    not_in_source = [w for w in declared if unicodedata.normalize("NFKC", w) not in original]
    topic = topic_forms(draft, [w for w in declared if w not in not_in_source])
    candidates = {lemma: surface for lemma, (surface, _) in too_hard.items()} | stats.unlisted
    topic_used = [
        lemma for lemma, surface in candidates.items() if lemma in topic or surface in topic
    ]
    for lemma in topic_used:
        too_hard.pop(lemma, None)
        stats.unlisted.pop(lemma, None)
    # Each word counts once: 容疑者 after every name is still one word to learn. Topic words are
    # left out of the share entirely, listed ones included.
    unlisted = len(stats.unlisted)
    distinct = len((stats.word_counts.keys() - set(topic_used)) | stats.unlisted.keys())

    hard, hard_problems = _over_hard_limit(too_hard, stats, target, hard_words)
    stretch, stretch_problems = _over_stretch_limit(next_level, stats, target, stretch_words)

    report = GradeReport(
        passed=False,
        stage="code",
        estimated_level=estimate_level(stats),
        coverage=round(coverage, 4),
        length_ratio=round(length_ratio(draft, source), 4),
        length_band=length_band(target, char_count(source), full_length_chars),
        unlisted_share=round(unlisted / distinct, 4) if distinct else 0.0,
        max_unlisted_share=max_unlisted_share,
        next_level_words=sorted(next_level.values()),
        words_above=_words_above(stats, target, topic_used),
        known_words=known_hard_words(stats, target),
        offending_words=hard + stretch,
        unlisted_words=sorted(stats.unlisted.values()),
        topic_words_used=topic_used,
        warnings=sentence_warnings(draft, target)
        + kanji_warnings(draft, target, words, topic, terms, known)
        + topic_warnings(not_in_source),
    )
    report.problems = [
        *hard_problems,
        *stretch_problems,
        *_coverage_problems(report, target),
        *_unlisted_problems(report, unlisted, distinct),
    ]
    report.passed = not report.problems
    if not report.length_ok:
        report.length_note = _length_note(draft, source, report.length_band)
    return report
