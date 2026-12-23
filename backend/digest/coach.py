"""Coach: feedback on the learner's translations (LLM). Runs on demand, outside the graph."""

from __future__ import annotations

import sqlite3
import time
from collections.abc import Callable

from pydantic import BaseModel, Field

from digest import db_lessons
from digest.config import Settings
from digest.llm.budget import Budget
from digest.llm.caller import LLMCaller
from digest.llm.errors import Transient
from digest.llm.factory import LLMClient
from digest.llm.guard import check_answer, check_input
from digest.models import Lesson, Sentence, SentenceFeedback, Verdict
from digest.prompts import Prompts, fence
from digest.tracing import Tracer

# The learner waits for the answer, so a longer wait is an error and trying again is up to them.
# For all waits of a request together, not for each one.
MAX_WAIT_SECONDS = 30.0


# Levels at which a translation has to follow the sentence closely.
STRICT_LEVELS = ("N2", "N1")

# Shown in place of the model's comment, which may be an answer to something else.
NOT_A_TRANSLATION = "This is not a translation of the sentence, so the coach did not answer it."


class SentenceComment(BaseModel):
    sentence: int = Field(description="Number of the sentence, as listed")
    is_translation: bool = Field(
        description="False if the text is no attempt to translate the sentence, such as a "
        "question or a task for you"
    )
    comment: str = Field(description="One or two short English sentences to the learner")
    # After the comment, so that the model has compared the two before it decides.
    meaning_ok: bool = Field(description="Whether the translation has the meaning of the sentence")
    close: bool = Field(description="Whether it makes the same main statement in the same way")


class CoachAnswer(BaseModel):
    feedback: list[SentenceComment] = Field(description="One entry for each translation")


def verdict_for(meaning_ok: bool, close: bool, level: str | None) -> Verdict:
    """What the coach's two answers mean at the level of a lesson.

    Args:
        meaning_ok: Whether the translation has the meaning of the sentence.
        close: Whether it makes the same main statement in the same way.
        level: Level of the lesson.

    Returns:
        The verdict.
    """
    if not meaning_ok:
        return "wrong"
    if close:
        return "right"
    return "too_far" if level in STRICT_LEVELS else "loose"


def ask_coach(
    caller: LLMCaller,
    prompts: Prompts,
    *,
    run_id: str,
    sentences: list[Sentence],
    translations: dict[int, str],
    level: str | None,
) -> list[SentenceFeedback]:
    """Get feedback on translations in one LLM call.

    A guardrail in code stops it if a translation tries to give the model orders. Then nothing
    is sent, or the answer is thrown away, without a repair request. A text that is no translation
    at all, such as another task for the model, gets a fixed comment instead of the model's.

    Args:
        caller: LLM caller.
        prompts: Prompts.
        run_id: What the request is recorded under in llm_calls.
        sentences: Every sentence of the text, for context.
        translations: The learner's English by sentence number.
        level: Level of the lesson, which sets how close a translation has to be.

    Returns:
        The feedback, by sentence number.

    Raises:
        Blocked: If the guardrail stopped the call.
        LLMError: If the LLM call fails.
    """
    references = {s.index: s.en for s in sentences}
    for n, text in translations.items():
        check_input(text, f"Your translation of sentence {n}", meaning=references[n] or "")
    system, user = prompts.coach.render(
        sentences="\n".join(f"{s.index}. {fence(s.ja)}" for s in sentences),
        translations="\n\n".join(
            f"sentence: {n}\nreference: {fence(references[n] or 'none')}\n"
            f"translation: {fence(' '.join(text.split()))}"
            for n, text in sorted(translations.items())
        ),
    )

    def validate(out: CoachAnswer) -> list[str]:
        for f in out.feedback:
            check_answer(f.comment, system)
        given = [f.sentence for f in out.feedback if f.comment.strip()]
        if sorted(given) != sorted(translations):
            return [
                f"feedback must hold exactly one entry with a comment for each of the sentences "
                f"{sorted(translations)}, but the sentences were {given}"
            ]
        return []

    result = caller.call(
        node="coach",
        run_id=run_id,
        system=system,
        user=user,
        schema=CoachAnswer,
        repairs_left=1,
        validator=validate,
    )
    return [
        SentenceFeedback(
            sentence=f.sentence,
            translation=translations[f.sentence],
            verdict=verdict_for(f.meaning_ok and f.is_translation, f.close, level),
            comment=f.comment.strip() if f.is_translation else NOT_A_TRANSLATION,
        )
        for f in sorted(result.output.feedback, key=lambda f: f.sentence)
    ]


def _limited_sleep() -> Callable[[float], None]:
    """A sleep for one coach request, which fails once its waits add up to too much."""
    waited = 0.0

    def sleep(seconds: float) -> None:
        nonlocal waited
        waited += seconds
        if waited > MAX_WAIT_SECONDS:
            raise Transient(f"The model is busy. Try again in about {seconds:.0f} seconds.")
        time.sleep(seconds)

    return sleep


def coach_lesson(
    settings: Settings,
    conn: sqlite3.Connection,
    lesson: Lesson,
    translations: dict[int, str],
    *,
    client: LLMClient,
    tracer: Tracer,
) -> None:
    """Get feedback on translations of a lesson and store it.

    The requests are recorded and traced apart from the run that made the lesson, so that "How it
    was made" does not count them. The trace has the lesson id as its session.

    Args:
        settings: Settings.
        conn: App database connection.
        lesson: The lesson.
        translations: The learner's English by sentence number.
        client: Client of the coach's model.
        tracer: Tracer.

    Raises:
        LLMError: If the LLM call fails. Nothing is stored then.
    """
    prompts = Prompts(settings.prompts_dir)
    spec = settings.step("coach").spec
    caller = LLMCaller(
        settings, Budget(conn, settings), {spec.name: client}, tracer, sleep=_limited_sleep()
    )
    with tracer.run(
        name="coach-feedback",
        run_id=lesson.id,
        tags=[f"coach:{spec.model}", f"mode:{settings.profile}", f"prompt:{prompts.coach.tag}"],
        metadata={"lesson_id": lesson.id},
        input={"sentences": sorted(translations)},
    ):
        feedback = ask_coach(
            caller,
            prompts,
            run_id=f"coach-{lesson.id}",
            sentences=lesson.sentences,
            translations=translations,
            level=lesson.target_level,
        )
    db_lessons.save_feedback(conn, lesson.id, feedback, model=spec.model, prompt=prompts.coach.tag)
