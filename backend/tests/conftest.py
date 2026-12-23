from __future__ import annotations

import hashlib
import html
import json
import re
import sqlite3
import textwrap
from collections.abc import Callable, Iterator
from dataclasses import dataclass, field
from datetime import date
from pathlib import Path
from typing import Any

import pydantic
import pytest

from digest import db
from digest.config import Settings, load_settings
from digest.grading.wordlist import WordList
from digest.llm.errors import LLMError
from digest.llm.factory import LLMResult
from digest.models import Article, CatalogItem, Licence

REPO_ROOT = Path(__file__).resolve().parents[2]

CONFIG = textwrap.dedent(
    """
    llm:
      profile: main
      models:
        main:
          model: gemini-4-hydrogen
          price: {input: 3, output: 15}
          max_output_tokens: 32768
          thinking: [low, medium]
          rpd: 20
          rpm: 5
        lite:
          model: gemini-3.5-flash-lite
          price: {input: 0.3, output: 2.5}
          rpd: 500
          rpm: 15
      profiles:
        main:
          default: {model: lite}
          simplifier: {model: main, thinking: medium}
          fidelity_check: {model: main}
          translator: {model: main}
        lite:
          default: {model: lite}
      budget: {monthly_eur: 5, usd_per_eur: 1.25}
      max_repairs_per_run: 2
    lesson:
      default_level: N3
      stretch_words: 5
      hard_words: 0
      max_unlisted_share: 0.15
      full_length_chars: 0
      part_chars: 1200
      max_drafts: 3
      curator_candidates: 8
    sources:
      wikinews: {dump_date: "20261201"}
    user_agent: "JPReader-test"
    """
)


@pytest.fixture
def make_settings(tmp_path: Path) -> Callable[..., Settings]:
    """Factory for settings from a test config and an explicit env dict. Never reads .env.

    Args:
        tmp_path: Test directory.

    Returns:
        A function taking env overrides as keyword arguments.
    """
    config = tmp_path / "config.yaml"
    config.write_text(CONFIG, encoding="utf-8")

    def make(**env: str) -> Settings:
        base = {
            "API_KEY_FREE": "test-free",
            "API_KEY_PAID": "test-paid",
            "DIGEST_DATA_DIR": str(tmp_path / "data"),
        }
        settings = load_settings(config, env={**base, **env}, load_env_file=False)
        # Tests use the real prompts from the repo.
        object.__setattr__(settings, "prompts_dir", REPO_ROOT / "prompts")
        return settings

    return make


@pytest.fixture
def settings(make_settings: Callable[..., Settings]) -> Settings:
    """Default test settings.

    Args:
        make_settings: Settings factory.

    Returns:
        The settings.
    """
    return make_settings()


@pytest.fixture
def conn(settings: Settings) -> Iterator[sqlite3.Connection]:
    """App database for the test, closed afterwards.

    Args:
        settings: Test settings.

    Yields:
        The connection.
    """
    c = db.connect(settings.db_path)
    yield c
    c.close()


@pytest.fixture
def open_db() -> Iterator[Callable[[Settings], sqlite3.Connection]]:
    """Opens the app database of other settings than the default ones. All are closed afterwards.

    Yields:
        A function taking settings and returning a connection.
    """
    opened: list[sqlite3.Connection] = []

    def open_(settings: Settings) -> sqlite3.Connection:
        opened.append(db.connect(settings.db_path))
        return opened[-1]

    yield open_
    for c in opened:
        c.close()


@pytest.fixture
def cp() -> Iterator[sqlite3.Connection]:
    """Checkpoint database shared by the runs of a test.

    Yields:
        The connection.
    """
    c = sqlite3.connect(":memory:", check_same_thread=False)
    yield c
    c.close()


# Small word list: enough to grade the test drafts. Levels are rough.
WORDS = [
    ("日本", "にほん", "N5"),
    ("会社", "かいしゃ", "N5"),
    ("新しい", "あたらしい", "N5"),
    ("電車", "でんしゃ", "N5"),
    ("作る", "つくる", "N5"),
    ("速い", "はやい", "N5"),
    ("人", "ひと", "N5"),
    ("乗る", "のる", "N5"),
    ("駅", "えき", "N5"),
    ("走る", "はしる", "N5"),
    ("静か", "しずか", "N5"),
    ("話す", "はなす", "N5"),
    ("来年", "らいねん", "N5"),
    ("使う", "つかう", "N5"),
    ("考える", "かんがえる", "N4"),
    ("する", "する", "N5"),
    ("ある", "ある", "N5"),
    ("いる", "いる", "N5"),
    ("町", "まち", "N5"),
    ("多い", "おおい", "N5"),
    ("集まる", "あつまる", "N4"),
    ("続く", "つづく", "N4"),
    ("目標", "もくひょう", "N2"),
    ("報道", "ほうどう", "N1"),
    ("抗議", "こうぎ", "N1"),
    ("達成", "たっせい", "N1"),
    ("住民", "じゅうみん", "N2"),
]

EASY_SENTENCE = "日本の会社が新しい電車を作りました。"
HARD_SENTENCE = "報道によると、住民の抗議が続き、会社は目標を達成した。"
SOURCE_TEXT = (
    "日本の鉄道会社は二十三日、新しい電車の試験走行を報道陣に公開した。"
    "新型車両は最高時速三百二十キロで走ることを目指して開発された。"
) * 5  # about 300 characters


@pytest.fixture
def words() -> WordList:
    """The small test word list.

    Returns:
        The word list.
    """
    return WordList.from_entries(WORDS)


def text_of_ratio(sentence: str, source: str, ratio: float) -> str:
    """Repeat a sentence until the text is about ratio of the source length.

    Args:
        sentence: Sentence to repeat.
        source: Text to measure against.
        ratio: Wanted length ratio.

    Returns:
        The text, at least one sentence long.
    """
    from digest.text import char_count

    target = char_count(source) * ratio
    out = ""
    while char_count(out) + char_count(sentence) <= target:
        out += sentence
    return out or sentence


# --- fake LLM -----------------------------------------------------------------------------------

Responder = Callable[[str, str, type[pydantic.BaseModel]], object]


@dataclass
class FakeClient:
    """Scripted LLM client. Each response is a dict (returned as JSON), a raw string
    (returned as-is, so invalid JSON triggers a repair), an LLMError (raised), or a callable
    (system, user, schema) -> one of those."""

    provider: str
    model: str
    script: dict[str, list[object]] = field(default_factory=dict)  # schema name -> responses
    # Used when the script has nothing for a schema. Same kinds of values as in script.
    defaults: dict[str, object] = field(default_factory=dict)
    calls: list[tuple[str, str, str]] = field(default_factory=list)  # (schema, system, user)
    thinking: str | None = None  # level of the last call

    def generate(
        self,
        *,
        system: str,
        user: str,
        schema: type[pydantic.BaseModel],
        max_output_tokens: int,
        thinking: str | None = None,
    ) -> LLMResult:
        """Return the next scripted response for the schema.

        Args:
            system: System prompt.
            user: User prompt.
            schema: Expected output model.
            max_output_tokens: Ignored.
            thinking: Kept in self.thinking.

        Returns:
            The response with fixed token counts.

        Raises:
            AssertionError: If the script has run out.
            LLMError: If the scripted response is an error.
            InvalidOutput: If the response does not match the schema.
        """
        self.calls.append((schema.__name__, system, user))
        self.thinking = thinking
        queue = self.script.get(schema.__name__)
        if queue:
            response = queue.pop(0)
        elif schema.__name__ in self.defaults:
            response = self.defaults[schema.__name__]
        else:
            raise AssertionError(f"No scripted response left for {schema.__name__}")
        if callable(response) and not isinstance(response, type):
            response = response(system, user, schema)
        if isinstance(response, LLMError):
            raise response
        raw = response if isinstance(response, str) else json.dumps(response, ensure_ascii=False)
        from digest.llm.factory import _validate

        return _validate(schema, raw, 100, 50)

    def close(self) -> None:
        """Nothing to release."""


def pick_first_candidate(system: str, user: str, schema: type[pydantic.BaseModel]) -> dict:
    """Scripted curator answer choosing the first listed candidate.

    Args:
        system: System prompt.
        user: User prompt listing the candidates.
        schema: Expected output model.

    Returns:
        A CuratorChoice as a dict.
    """
    candidate_id = re.search(r"id: (\S+)", user)[1]
    return {
        "candidate_id": candidate_id,
        "reason": "Clear single story.",
        "content_tags": ["transport"],
    }


FAITHFUL = {"issues": []}


def translate_all(system: str, user: str, schema: type[pydantic.BaseModel]) -> dict:
    """Scripted translator answer: one line per numbered sentence, a meaning for every word.

    Args:
        system: System prompt.
        user: User prompt listing sentences and words.
        schema: Expected output model.

    Returns:
        A Translation as a dict.
    """
    sentences = re.search(r"<sentences>\n(.*?)\n</sentences>", user, re.S)[1].splitlines()
    words = re.search(r"<words>\n(.*?)\n</words>", user, re.S)[1].splitlines()
    return {
        "sentences": [{"index": i, "en": f"Sentence {i}."} for i in range(1, len(sentences) + 1)],
        "glossary": [{"word": w, "meaning": f"meaning of {w}"} for w in words if w != "(none)"],
        "grammar_notes": [
            {"sentence": 1, "phrase": "が", "pattern": "が", "explanation": "Subject marker."}
        ],
    }


VOICES = [(3, "ずんだもん", "ノーマル"), (21, "剣崎雌雄", "ノーマル")]


@dataclass
class FakeSpeech:
    """Speech engine that writes small files named like the real cache, or is down when up is
    False. Usable as a context manager, like the real client."""

    audio_dir: Path
    up: bool = True
    reading: str | None = None  # what it "says"; None means as Sudachi reads it
    speaker: int = 3
    spoken: list[str] = field(default_factory=list)
    closed: bool = False

    def voices(self) -> list[Any]:
        """The voices in VOICES.

        Returns:
            The voices.

        Raises:
            SpeechUnavailable: If the engine is down.
        """
        from digest.speech.voicevox import SpeechUnavailable, Voice

        if not self.up:
            raise SpeechUnavailable("connection refused")
        return [Voice(speaker=i, character=c, style=st) for i, c, st in VOICES]

    def credit(self) -> str:
        """Credit line of the voice.

        Returns:
            The credit.

        Raises:
            SpeechUnavailable: If the engine is down.
        """
        return next(v.credit for v in self.voices() if v.speaker == self.speaker)

    def close(self) -> None:
        """Record that the engine was closed."""
        self.closed = True

    def __enter__(self) -> FakeSpeech:
        return self

    def __exit__(self, *exc: object) -> None:
        self.close()

    def speak(self, text: str) -> Any:
        """Write a fake WAV.

        Args:
            text: Sentence.

        Returns:
            The Spoken result.

        Raises:
            SpeechUnavailable: If the engine is down.
        """
        from digest.grading.tokeniser import tokenize
        from digest.speech.voicevox import SpeechUnavailable, Spoken

        if not self.up:
            raise SpeechUnavailable("connection refused")
        self.spoken.append(text)
        self.audio_dir.mkdir(parents=True, exist_ok=True)
        key = hashlib.sha256(f"{self.speaker}:{text}".encode()).hexdigest()[:32]
        path = self.audio_dir / f"{key}.wav"
        path.write_bytes(b"RIFF")
        reading = self.reading
        if reading is None:
            reading = "".join(t.surface_reading for t in tokenize(text) if t.pos[0] != "補助記号")
        return Spoken(path, reading)


CLEAN_GRAMMAR = {"offending_grammar": [], "hard_unlisted_words": [], "estimated_level": "N4"}


def add_article(
    conn: sqlite3.Connection,
    *,
    article_id: str = "wikinews:1",
    source: str = "wikinews",
    text: str = SOURCE_TEXT,
    **kw: Any,
) -> Article:
    """Store an article and its catalog item.

    Args:
        conn: Database connection.
        article_id: Article id.
        source: Source name.
        text: Article text.
        **kw: Overrides for title, published_on or licence.

    Returns:
        The article.
    """
    article = Article(
        id=article_id,
        source=source,
        title=kw.get("title", "新型電車を公開"),
        author="ウィキニュースの寄稿者 (Wikinews contributors)",
        url="https://ja.wikinews.org/wiki/test",
        published_on=kw.get("published_on", date(2012, 10, 21)),
        text=text,
        licence=kw.get(
            "licence",
            Licence(
                code="CC-BY-4.0",
                url="https://creativecommons.org/licenses/by/4.0/",
                allow_adapt=True,
                allow_share=True,
                share_alike=False,
            ),
        ),
    )
    db.upsert_article(conn, article, raw_text=text, revision_id="1", revised_at="2012-10-21")
    db.ensure_catalog_item(
        conn,
        CatalogItem(
            id=article.id,
            source=source,
            article_id=article.id,
            title=article.title,
            opening=text[:200],
        ),
    )
    return article


# --- tadoku.org ---------------------------------------------------------------------------------

UPLOADS = "https://tadoku.org/japanese/wp-content/uploads"
ND_NOTICE = '<a href="https://creativecommons.org/licenses/by-nc-nd/4.0/">CC BY-NC-ND 4.0</a>'


def tadoku_list_item(
    book_id: int,
    title: str,
    level: str,
    *,
    narrated: bool = True,
    notice: str = ND_NOTICE,
    new: bool = False,
) -> str:
    """A book on the list page of tadoku.org, with the parts of its markup that the app reads.

    Args:
        book_id: Number of the book.
        title: Title, as HTML.
        level: "start" or "0" to "5".
        narrated: Whether it has the narration icon.
        notice: Licence notice.
        new: Whether it has the badge of a new book.

    Returns:
        The HTML.
    """
    badge = '<span class="bl-new">NEW</span>' if new else ""
    icon = '<a href="https://tadoku.org/japanese/book-search?attr=030"></a>' if narrated else ""
    data_level = "l-start" if level == "start" else f"l{level}"
    return f"""<div class="col-6 freebooks-book-item" data-level="{data_level}"
      data-keywords="{html.escape(notice)}">
      <div class="bl-title"> {badge}
        <a href="https://tadoku.org/japanese/book/{book_id}/">
          {title} </a></div>
      <div class="bl-icons">{icon}</div></div>"""


def tadoku_book_page(
    name: str,
    *,
    credits: tuple[str, ...] = ("<ruby>作<rt>さく</rt></ruby>：<ruby>任<rt>にん</rt></ruby>",),
    notice: str = ND_NOTICE,
) -> str:
    """A book's own page on tadoku.org, with the parts of its markup that the app reads.

    Args:
        name: Name of its files.
        credits: Lines of credit, as HTML.
        notice: Licence notice.

    Returns:
        The HTML.
    """
    lines = "".join(f"<li>{c}</li>" for c in credits)
    return f"""<div class = "bd-author"> <ul> {lines} </ul> </div> <td>{notice}</td>
      <audio><source src="{UPLOADS}/{name}a.mp3?_=1" /><a href="{UPLOADS}/{name}a.mp3">x</a></audio>
      <li><a href="{UPLOADS}/{name}p.pdf" download><i></i> PDF(印刷用)</a></li>
      <li><a href="{UPLOADS}/{name}e.pdf" download><i></i> PDF(電子本)<span>｜PDF</span></a></li>"""
