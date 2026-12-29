"""VOICEVOX Engine client (docs/areas/speech.md). One WAV per sentence, cached by content."""

from __future__ import annotations

import hashlib
import json
import unicodedata
from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import dataclass
from pathlib import Path
from types import TracebackType
from typing import Any, Protocol, Self

import httpx
import yaml
from pydantic import BaseModel

from digest.speech.readings import correct_nani, nani_readings


def _plain(text: str) -> str:
    """One width for all characters. The engine stores surfaces in full width."""
    return unicodedata.normalize("NFKC", text)


class SpeechUnavailable(Exception):
    """The engine is not running, cannot answer, or answers in a way we cannot use."""


class ReadingFix(BaseModel):
    surface: str
    pronunciation: str  # katakana
    accent_type: int = 0


class Voice(BaseModel):
    speaker: int  # style id, as used by /audio_query and /synthesis
    character: str
    style: str

    @property
    def credit(self) -> str:
        """Credit line the voice's terms ask for (D22).

        Returns:
            For example "VOICEVOX:剣崎雌雄".
        """
        return f"VOICEVOX:{self.character}"


@dataclass(frozen=True)
class Spoken:
    path: Path
    reading: str  # katakana, as the engine says it


class SpeechEngine(Protocol):
    def credit(self) -> str:
        """Credit line for the voice.

        Returns:
            For example "VOICEVOX:剣崎雌雄".

        Raises:
            SpeechUnavailable: If the engine does not answer.
        """
        ...

    def speak(self, text: str) -> Spoken:
        """Generate or reuse the audio of one sentence.

        Args:
            text: Japanese sentence.

        Returns:
            The audio file and the reading used.

        Raises:
            SpeechUnavailable: If the engine does not answer.
        """
        ...


def load_reading_fixes(path: Path) -> list[ReadingFix]:
    """Read data/readings.yaml.

    Args:
        path: The file. A missing file means no fixes.

    Returns:
        The fixes.
    """
    if not path.exists():
        return []
    return [ReadingFix.model_validate(r) for r in yaml.safe_load(path.read_text("utf-8")) or []]


def spoken_reading(query: dict) -> str:
    """Reading in an audio query.

    Args:
        query: Response of /audio_query.

    Returns:
        Katakana without accents and pauses.
    """
    return "".join(m["text"] for phrase in query["accent_phrases"] for m in phrase["moras"])


@contextmanager
def _unexpected_answer(path: str) -> Iterator[None]:
    """Turn an answer of the wrong shape into SpeechUnavailable."""
    try:
        yield
    except (KeyError, TypeError, AttributeError) as e:
        raise SpeechUnavailable(
            f"VOICEVOX {path}: unexpected answer ({type(e).__name__}: {e})"
        ) from None


class Voicevox:
    """VOICEVOX Engine over HTTP. Close it, or use it as a context manager."""

    def __init__(
        self,
        base_url: str,
        speaker: int,
        audio_dir: Path,
        fixes: list[ReadingFix],
        transport: httpx.BaseTransport | None = None,
    ) -> None:
        self.speaker = speaker
        self.audio_dir = audio_dir
        self.fixes = fixes
        # Synthesis of a long sentence takes a while on CPU.
        timeout = httpx.Timeout(120, connect=3)
        self._http = httpx.Client(base_url=base_url, timeout=timeout, transport=transport)
        self._version: str | None = None

    def close(self) -> None:
        """Close the HTTP connections."""
        self._http.close()

    def __enter__(self) -> Self:
        return self

    def __exit__(
        self,
        exc_type: type[BaseException] | None,
        exc: BaseException | None,
        tb: TracebackType | None,
    ) -> None:
        self.close()

    def _request(self, method: str, path: str, **kwargs: Any) -> httpx.Response:
        try:
            response = self._http.request(method, path, **kwargs)
            response.raise_for_status()
        except httpx.HTTPError as e:
            reason = str(e) or type(e).__name__
            raise SpeechUnavailable(f"VOICEVOX {method} {path}: {reason}") from None
        return response

    def _json(self, method: str, path: str, **kwargs: Any) -> Any:
        response = self._request(method, path, **kwargs)
        try:
            return response.json()
        except ValueError:
            raise SpeechUnavailable(f"VOICEVOX {method} {path}: answer is not JSON") from None

    def _prepare(self) -> str:
        """Apply the reading fixes once and return the engine version."""
        if self._version is None:
            version = str(self._json("GET", "/version"))
            self._apply_fixes()
            self._version = version
        return self._version

    def _apply_fixes(self) -> None:
        # Entries that are not in our file are left alone.
        stored = {
            _plain(word["surface"]): (uuid, word)
            for uuid, word in self._json("GET", "/user_dict").items()
        }
        for fix in self.fixes:
            uuid, word = stored.get(_plain(fix.surface), (None, None))
            if word is None:
                self._request("POST", "/user_dict_word", params=fix.model_dump())
            elif (word["pronunciation"], word["accent_type"]) != (
                fix.pronunciation,
                fix.accent_type,
            ):
                self._request("PUT", f"/user_dict_word/{uuid}", params=fix.model_dump())

    def voices(self) -> list[Voice]:
        """Every style the engine offers.

        Returns:
            The voices, in the engine's order.

        Raises:
            SpeechUnavailable: If the engine does not answer.
        """
        with _unexpected_answer("/speakers"):
            return [
                Voice(speaker=style["id"], character=character["name"], style=style["name"])
                for character in self._json("GET", "/speakers")
                for style in character["styles"]
            ]

    def credit(self) -> str:
        """See SpeechEngine.credit.

        Returns:
            The credit line.

        Raises:
            SpeechUnavailable: If the engine does not answer or has no such voice.
        """
        for voice in self.voices():
            if voice.speaker == self.speaker:
                return voice.credit
        raise SpeechUnavailable(f"VOICEVOX has no voice with style id {self.speaker}.")

    def speak(self, text: str) -> Spoken:
        """See SpeechEngine.speak.

        Args:
            text: Japanese sentence.

        Returns:
            The audio file and the reading used.

        Raises:
            SpeechUnavailable: If the engine does not answer or its answer cannot be used.
        """
        with _unexpected_answer("speech"):
            return self._speak(text)

    def _correct_nani(self, query: dict, nani: list[tuple[str, str]]) -> None:
        kana = correct_nani(query["kana"], nani)
        if kana != query["kana"]:
            params = {"speaker": self.speaker, "text": kana, "is_kana": True}
            query["accent_phrases"] = self._json("POST", "/accent_phrases", params=params)
            query["kana"] = kana

    def _speak(self, text: str) -> Spoken:
        version = self._prepare()
        # A changed fix must not return the old audio, so the fixes used are part of the key.
        fixes = [f.model_dump() for f in self.fixes if _plain(f.surface) in _plain(text)]
        used = [text, self.speaker, version, fixes]
        nani = nani_readings(text)
        if nani:  # only then, so that all other audio keeps its key
            used.append(nani)
        key = hashlib.sha256(json.dumps(used, ensure_ascii=False).encode()).hexdigest()[:32]
        wav, query_file = self.audio_dir / f"{key}.wav", self.audio_dir / f"{key}.json"
        if wav.exists() and query_file.exists():
            return Spoken(wav, spoken_reading(json.loads(query_file.read_text("utf-8"))))

        params = {"speaker": self.speaker}
        query = self._json("POST", "/audio_query", params={**params, "text": text})
        if nani:
            self._correct_nani(query, nani)
        reading = spoken_reading(query)  # before synthesis: a query we cannot read is not cached
        audio = self._request("POST", "/synthesis", params=params, json=query).content
        self.audio_dir.mkdir(parents=True, exist_ok=True)
        query_file.write_text(json.dumps(query, ensure_ascii=False), "utf-8")
        partial = wav.with_suffix(".part")
        partial.write_bytes(audio)
        partial.replace(wav)
        return Spoken(wav, reading)
