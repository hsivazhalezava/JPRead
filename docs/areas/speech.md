# Speech

Code: `digest/speech/`.

- Run `voicevox/voicevox_engine` (CPU image) in Docker Compose, pinned to `cpu-0.26.2` (D22).
- For each sentence: `POST /audio_query`, then `POST /synthesis`. Cache by a hash of text, voice and settings.
- Generate at normal speed. The player changes speed in the browser with pitch preserved.
- Compare the engine's reading with Sudachi's. Log mismatches and show a "!" after the sentence in Read.
- Allow pronunciation fixes in `data/readings.yaml`, applied through the engine's user dictionary.
- Show the voice credit in the player and README, in the form `VOICEVOX:<character name>`. The voice is 剣崎雌雄; terms checked in D22.
- If VOICEVOX is down, save the lesson without audio and offer "Make audio" later.

## Decisions

### D22. VOICEVOX and readings

- Voice: 剣崎雌雄. Audio needs the credit `VOICEVOX:<name>`, read from the engine so that it follows the chosen voice.
- Terms were checked for 剣崎雌雄 and ずんだもん only (2026-12-18). Check any other voice before publishing audio made with it. ずんだもん's [guideline](https://zunko.jp/con_ongen_kiyaku.html) forbids political use. The owner judged that reading news aloud for personal study is not that.
- Part of the [剣崎雌雄 terms](https://frontier.creatia.cc/fanclubs/413/posts/4507) is for members only and was not read. The public part asks for care with anything that could trouble living people.
- The engine's reading is compared with Sudachi's, and a difference is marked with "!" in Read. Either can be wrong: the engine misread 譲渡, Sudachi misreads some names.
- `data/readings.yaml` corrects the audio only. There is no way to correct furigana yet.
- Sudachi reads numbers digit by digit, so numbers in digits get no furigana. 日 and 人 have their own table (ふつか, よにん). Other counters use Sudachi's reading.
