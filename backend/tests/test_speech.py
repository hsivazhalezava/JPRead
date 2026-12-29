from __future__ import annotations

import hashlib
import json
from pathlib import Path

import httpx
import pytest

from digest.graph.nodes.speech import add_audio
from digest.models import Sentence
from digest.speech.readings import correct_nani, nani_readings, same_reading
from digest.speech.voicevox import (
    ReadingFix,
    SpeechUnavailable,
    Spoken,
    Voicevox,
    load_reading_fixes,
)
from tests.conftest import FakeSpeech

QUERY = {
    "accent_phrases": [{"moras": [{"text": "ズ"}, {"text": "ン"}]}],
    "kana": "ズン",
    "speedScale": 1.0,
}


@pytest.mark.parametrize(
    ("sentence", "spoken", "same"),
    [
        # Particles, long vowels and numbers are spelt differently by the engine.
        ("高校生は東京へ行った。", "コオコオセエワトオキョオエイッタ", True),
        ("ケーキを食べる。", "ケエキオタベル", True),
        ("2009年に1万2000人が来た。", "ニセンキュウネンニイチマンニセンニンガキタ", True),
        ("鶏肉を売った。", "トリニクオウッタ", False),
        ("西湖で見つかった。", "サイコデミツカッタ", False),
        ("彼（ら）は来た。", "カレラワキタ", True),
        ("一生懸命（いっしょうけんめい）だ。", "イッショオケンメエイッショオケンメエダ", True),
    ],
)
def test_same_reading(sentence: str, spoken: str, same: bool) -> None:
    assert same_reading(sentence, spoken) is same


@pytest.mark.parametrize(
    ("sentence", "said", "corrected"),
    [
        ("何ですか。", "ナ'ニデ_スカ", "ナ'ンデ_スカ"),
        ("これは何の話？", "コレワ'/ナ'ニノ/ハナシ'？", "コレワ'/ナ'ンノ/ハナシ'？"),
        ("何それ。", "ナンソ'レ", "ナニソ'レ"),
        ("何が何でも行く。", "ナ'ニガ/ナ'ニデモ/イク'", "ナ'ニガ/ナ'ンデモ/イク'"),
        ("何にもない。", "ナ'ニニモ/ナ'イ", "ナ'ンニモ/ナ'イ"),
        ("それは何？", "ソレワ'/ナ'ン？", "ソレワ'/ナ'ニ？"),
        # Right already.
        ("何は何でも。", "ナ'ニワ/ナ'ンデモ", "ナ'ニワ/ナ'ンデモ"),
        ("何人ですか。", "ナン'ニンデ_スカ", "ナン'ニンデ_スカ"),
        # 難が sounds like a wrong 何が, so nothing is changed.
        (
            "難が何か、何が難か。",
            "ナ'ンガ/ナ'ニカ、ナ'ニガ/ナ'ンカ",
            "ナ'ンガ/ナ'ニカ、ナ'ニガ/ナ'ンカ",
        ),
    ],
)
def test_nani_is_corrected_in_the_accent_notation(sentence: str, said: str, corrected: str) -> None:
    assert correct_nani(said, nani_readings(sentence)) == corrected


class Engine:
    """Minimal VOICEVOX Engine behind httpx.MockTransport."""

    def __init__(self) -> None:
        self.user_dict: dict[str, dict] = {
            "a": {"surface": "西湖", "pronunciation": "ニシコ", "accent_type": 0}
        }
        self.requests: list[str] = []

    def __call__(self, request: httpx.Request) -> httpx.Response:
        path = request.url.path
        self.requests.append(f"{request.method} {path}")
        if path == "/version":
            return httpx.Response(200, json="0.26.2")
        if path == "/speakers":
            return httpx.Response(
                200,
                json=[
                    {"name": "ずんだもん", "styles": [{"id": 3, "name": "ノーマル"}]},
                    {"name": "剣崎雌雄", "styles": [{"id": 21, "name": "ノーマル"}]},
                ],
            )
        if path == "/user_dict":
            return httpx.Response(200, json=self.user_dict)
        if path.startswith("/user_dict_word"):
            params = dict(request.url.params)
            word = {**params, "accent_type": int(params["accent_type"])}
            self.user_dict[path.rsplit("/", 1)[-1] if request.method == "PUT" else "new"] = word
            return httpx.Response(204 if request.method == "PUT" else 200, json="new")
        if path == "/audio_query":
            return httpx.Response(200, json=QUERY)
        if path == "/synthesis":
            assert json.loads(request.content) == QUERY
            return httpx.Response(200, content=b"RIFFwav")
        return httpx.Response(404)


def voicevox(tmp_path: Path, engine: Engine, fixes: list[ReadingFix]) -> Voicevox:
    return Voicevox("http://engine", 3, tmp_path / "audio", fixes, httpx.MockTransport(engine))


def test_speak_applies_fixes_once_and_caches(tmp_path: Path) -> None:
    engine = Engine()
    fixes = [
        ReadingFix(surface="西湖", pronunciation="サイコ", accent_type=1),
        ReadingFix(surface="鶏肉", pronunciation="トリニク", accent_type=0),
    ]
    with voicevox(tmp_path, engine, fixes) as vv:
        assert vv.credit() == "VOICEVOX:ずんだもん"
        first = vv.speak("西湖です。")
        assert first.path.read_bytes() == b"RIFFwav" and first.reading == "ズン"
        assert engine.user_dict["a"]["pronunciation"] == "サイコ"
        assert engine.user_dict["new"]["surface"] == "鶏肉"

        engine.requests.clear()
        assert vv.speak("西湖です。").path == first.path
        assert engine.requests == []  # cached, and the fixes were applied already

    # A changed fix for a word in the sentence gives new audio.
    with voicevox(
        tmp_path, engine, [ReadingFix(surface="西湖", pronunciation="ニシコ")]
    ) as changed:
        assert changed.speak("西湖です。").path != first.path


def test_speak_corrects_nani_before_synthesis(tmp_path: Path) -> None:
    said = {"accent_phrases": [{"moras": [{"text": "ナ"}, {"text": "ニ"}]}], "kana": "ナ'ニデ_スカ"}
    corrected = [{"moras": [{"text": "ナ"}, {"text": "ン"}]}]
    synthesised = []

    def engine(request: httpx.Request) -> httpx.Response:
        params = request.url.params
        match request.url.path:
            case "/version":
                return httpx.Response(200, json="0.26.2")
            case "/user_dict":
                return httpx.Response(200, json={})
            case "/audio_query":
                return httpx.Response(200, json=said)
            case "/accent_phrases":
                assert (params["text"], params["is_kana"]) == ("ナ'ンデ_スカ", "true")
                return httpx.Response(200, json=corrected)
        synthesised.append(json.loads(request.content))
        return httpx.Response(200, content=b"RIFFwav")

    with Voicevox("http://engine", 3, tmp_path, [], httpx.MockTransport(engine)) as vv:
        assert vv.speak("何ですか。").reading == "ナン"
        assert vv.speak("何ですか。").reading == "ナン"  # from the cache
    assert synthesised == [{"accent_phrases": corrected, "kana": "ナ'ンデ_スカ"}]


def test_only_audio_with_nani_has_a_new_cache_key(tmp_path: Path) -> None:
    def old_key(text: str) -> str:
        used = json.dumps([text, 3, "0.26.2", []], ensure_ascii=False)
        return hashlib.sha256(used.encode()).hexdigest()[:32]

    with voicevox(tmp_path, Engine(), []) as vv:
        assert vv.speak("駅だ。").path.stem == old_key("駅だ。")
        assert vv.speak("何か。").path.stem != old_key("何か。")


def test_a_changed_fix_gives_new_audio_when_the_text_has_another_width(tmp_path: Path) -> None:
    paths = set()
    for pronunciation in ("エーアイ", "アイ"):
        fix = ReadingFix(surface="AI", pronunciation=pronunciation)
        with voicevox(tmp_path, Engine(), [fix]) as vv:
            paths.add(vv.speak("ＡＩを使う。").path)
    assert len(paths) == 2


def test_engine_down_raises_speech_unavailable(tmp_path: Path) -> None:
    def refuse(request: httpx.Request) -> httpx.Response:
        raise httpx.ConnectError("connection refused")

    with (
        Voicevox("http://engine", 3, tmp_path, [], httpx.MockTransport(refuse)) as vv,
        pytest.raises(SpeechUnavailable, match="connection refused"),
    ):
        vv.speak("こんにちは。")


def test_reading_fixes_file(tmp_path: Path) -> None:
    assert load_reading_fixes(tmp_path / "missing.yaml") == []
    path = tmp_path / "readings.yaml"
    path.write_text("- {surface: 西湖, pronunciation: サイコ, accent_type: 1}\n", "utf-8")
    assert load_reading_fixes(path) == [
        ReadingFix(surface="西湖", pronunciation="サイコ", accent_type=1)
    ]


def test_repo_readings_file_loads() -> None:
    repo_file = Path(__file__).resolve().parents[2] / "data" / "readings.yaml"
    assert all(isinstance(f, ReadingFix) for f in load_reading_fixes(repo_file))


def test_error_without_a_message_names_its_type(tmp_path: Path) -> None:
    def time_out(request: httpx.Request) -> httpx.Response:
        raise httpx.ReadTimeout("")

    with (
        Voicevox("http://engine", 3, tmp_path, [], httpx.MockTransport(time_out)) as vv,
        pytest.raises(SpeechUnavailable, match="GET /speakers: ReadTimeout$"),
    ):
        vv.credit()


@pytest.mark.parametrize(
    ("path", "response", "message"),
    [
        ("/speakers", httpx.Response(200, text="<html>"), "not JSON"),
        ("/speakers", httpx.Response(200, json=[{"name": "x"}]), "unexpected answer"),
        ("/audio_query", httpx.Response(200, json={"moras": []}), "unexpected answer"),
    ],
)
def test_answer_that_cannot_be_used_is_speech_unavailable(
    tmp_path: Path, path: str, response: httpx.Response, message: str
) -> None:
    engine = Engine()

    def broken(request: httpx.Request) -> httpx.Response:
        return response if request.url.path == path else engine(request)

    with (
        Voicevox("http://engine", 3, tmp_path, [], httpx.MockTransport(broken)) as vv,
        pytest.raises(SpeechUnavailable, match=message),
    ):
        vv.credit() if path == "/speakers" else vv.speak("こんにちは。")


def test_voices_list_every_style_and_the_credit_follows_the_chosen_one(tmp_path: Path) -> None:
    transport = httpx.MockTransport(Engine())
    with Voicevox("http://engine", 21, tmp_path, [], transport) as vv:
        voices = [(v.speaker, v.character, v.style) for v in vv.voices()]
        assert voices == [(3, "ずんだもん", "ノーマル"), (21, "剣崎雌雄", "ノーマル")]
        assert vv.credit() == "VOICEVOX:剣崎雌雄"
    with (
        Voicevox("http://engine", 99, tmp_path, [], transport) as vv,
        pytest.raises(SpeechUnavailable, match="no voice with style id 99"),
    ):
        vv.credit()


def test_client_is_closed_after_use(tmp_path: Path) -> None:
    with voicevox(tmp_path, Engine(), []) as vv:
        assert vv.credit() == "VOICEVOX:ずんだもん"
    with pytest.raises(RuntimeError, match="closed"):
        vv.credit()


def test_audio_can_be_added_to_silent_sentences_later(tmp_path: Path) -> None:
    silent = [Sentence(index=1, ja="電車が来た。"), Sentence(index=2, ja="駅は静か。")]
    sentences, credit = add_audio(silent, FakeSpeech(tmp_path / "audio"), tmp_path, print)
    assert credit == "VOICEVOX:ずんだもん" and all(s.audio_path for s in sentences)


class Flaky:
    """Speaks the first sentence, then fails with an error the client does not expect."""

    def __init__(self, path: Path) -> None:
        self.path = path

    def credit(self) -> str:
        return "VOICEVOX:ずんだもん"

    def speak(self, text: str) -> Spoken:
        if text != "一。":
            raise OSError("No space left on device")
        self.path.write_bytes(b"RIFF")
        return Spoken(self.path, "イチ")


def test_unexpected_error_skips_the_remaining_audio(tmp_path: Path) -> None:
    sentences = [Sentence(index=1, ja="一。"), Sentence(index=2, ja="二。")]
    messages: list[str] = []
    out, credit = add_audio(sentences, Flaky(tmp_path / "1.wav"), tmp_path, messages.append)
    assert [s.audio_path for s in out] == ["1.wav", None]
    assert credit == "VOICEVOX:ずんだもん"
    assert "speech: unexpected error, audio skipped: OSError: No space left on device" in messages
