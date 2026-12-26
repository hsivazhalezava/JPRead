"""What the simplifier is told about the words the learner knows."""

from __future__ import annotations

from types import SimpleNamespace
from typing import Any

import pytest

from digest.config import Settings
from digest.grading.known import KnownWords
from digest.grading.wordlist import WordList
from digest.graph.deps import Deps
from digest.graph.nodes.simplifier import simplifier
from digest.graph.state import SimplifiedText
from digest.prompts import Prompts
from digest.tracing import Tracer
from tests.conftest import EASY_SENTENCE

SOURCES = ["wikinews", "paste", "scp_jp"]


@pytest.fixture
def prompt(settings: Settings, words: WordList) -> Any:
    """Function that returns the system and user prompt for a source text.

    Args:
        settings: Test settings.
        words: Word list.

    Returns:
        The function.
    """

    def render(source: str, text: str, *known: tuple[str, str], retry: bool = False) -> str:
        sent = []

        def call(**request: Any) -> SimpleNamespace:
            sent.append(request["system"] + request["user"])
            output = SimplifiedText(text=EASY_SENTENCE * 3, topic_words=[])
            return SimpleNamespace(output=output, repairs_used=0)

        deps = Deps(
            settings=settings,
            conn=None,
            caller=SimpleNamespace(call=call),
            words=words,
            prompts=Prompts(settings.prompts_dir),
            tracer=Tracer(),
            speech=None,
            lesson_date="2026-12-17",
            known_words=KnownWords(known),
        )
        state = {
            "run_id": "r",
            "target_level": "N3",
            "source_text": text,
            "article": {"source": source, "title": "電車", "published_on": "2012-10-21"},
        }
        if retry:
            state |= {
                "drafts": [{"index": 1, "text": EASY_SENTENCE}],
                "grade_reports": [{"problems": ["Too hard."]}],
            }
        simplifier(state, deps)
        return sent[0]

    return render


@pytest.mark.parametrize("source", SOURCES)
def test_known_hard_words_of_the_source_are_named(prompt: Any, source: str) -> None:
    text = "会社は報道に抗議し、野球をした。"
    known = [("会社", "かいしゃ"), ("報道", "ほうどう"), ("野球", "やきゅう"), ("達成", "たっせい")]
    # 会社 is easy anyway, and 達成 is not in the source.
    assert "<known_words>\n報道\n野球\n</known_words>" in prompt(source, text, *known)
    retried = prompt(source, text, *known, retry=True)
    assert "</known_words>\n\nThis is a retry." in retried


@pytest.mark.parametrize("source", SOURCES)
@pytest.mark.parametrize("retry", [False, True])
def test_the_prompt_is_unchanged_without_a_known_hard_word(
    prompt: Any, source: str, retry: bool
) -> None:
    text = "会社は報道に抗議した。"
    before = prompt(source, text, retry=retry)
    known = [("会社", "かいしゃ"), ("達成", "たっせい")]
    assert prompt(source, text, *known, retry=retry) == before
    assert "known" not in before.lower()
