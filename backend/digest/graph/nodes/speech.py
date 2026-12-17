"""Speech: one audio file per sentence. The lesson is saved without audio if VOICEVOX is down."""

from __future__ import annotations

import logging
from collections.abc import Callable
from pathlib import Path

from digest.graph.deps import Deps
from digest.graph.state import LessonState
from digest.models import Sentence
from digest.speech.readings import same_reading
from digest.speech.voicevox import SpeechEngine, SpeechUnavailable

log = logging.getLogger(__name__)


def add_audio(
    sentences: list[Sentence],
    engine: SpeechEngine,
    data_dir: Path,
    progress: Callable[[str], None],
) -> tuple[list[Sentence], str | None]:
    """Generate audio for sentences, stopping at the first one the engine cannot do.

    Audio is optional and can be made later with `digest speech`, so no error stops the run here:
    an unexpected one is logged with its traceback and the remaining sentences get no audio.

    Args:
        sentences: Sentences of a lesson.
        engine: Speech engine.
        data_dir: Data directory, which audio paths are relative to.
        progress: Receives progress messages.

    Returns:
        The sentences, with audio where it worked, and the voice credit if any has audio.
    """
    out = [s.model_copy() for s in sentences]
    done = 0
    credit = None
    try:
        credit = engine.credit()
        for s in out:
            spoken = engine.speak(s.ja)
            s.audio_path = spoken.path.relative_to(data_dir).as_posix()
            s.check_reading = not same_reading(s.ja, spoken.reading)
            if s.check_reading:
                progress(f"speech: check reading of sentence {s.index}: {s.ja} -> {spoken.reading}")
            done += 1
    except SpeechUnavailable as e:
        progress(f"speech: {e}")
    except Exception as e:
        log.exception("Speech generation failed")
        progress(f"speech: unexpected error, audio skipped: {type(e).__name__}: {e}")
    progress(f"speech: audio for {done} of {len(out)} sentences")
    return out, credit if any(s.audio_path for s in out) else None


def speech(state: LessonState, deps: Deps) -> dict:
    """Add audio to the sentences.

    Args:
        state: Graph state.
        deps: Node dependencies.

    Returns:
        State update with the sentences and voice credit.
    """
    sentences = [Sentence.model_validate(s) for s in state["sentences"]]
    sentences, credit = add_audio(sentences, deps.speech, deps.settings.data_dir, deps.progress)
    return {"sentences": [s.model_dump(mode="json") for s in sentences], "voice_credit": credit}
