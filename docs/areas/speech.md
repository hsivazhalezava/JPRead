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
- Sudachi reads numbers digit by digit, so numbers in digits get no furigana. Common counters have rules (D45). Other counters use Sudachi's reading.

### D45. Counter readings by rules in code

Sudachi reads a number and its counter one by one: 3匹 was ひき and 四時 was よんじ. `digest/grading/counters.py` reads the two together.

- The rules are adapted from [ichiran](https://github.com/tshatrov/ichiran) (MIT, notice beside the file): one general rule by the first sound of the counter and the end of the number, and exceptions for single counters. Tofugu's reading tables were used only to check them, because they have no licence and cover 21 of our counters.
- Where two readings are right, the more common one is shown: じゅっぷん, さんがい, さんわ. So some differ from ichiran, which was made to recognise words and may list a rarer reading first.
- Digits get a reading only where the counter changes it: いっ over the 1 of 1本, nothing over the 2 of 2本.
- Readings of 列, 柱, 部屋, 対 and カップ are from [benricho](https://www.benricho.org/kazu/kids/hatsuon.html). It gives several for some numbers: さんへや is shown, not みへや, and いちカップ, not ひとカップ. For カップ, [Tofugu](https://www.tofugu.com/japanese/japanese-counters-kappu/) also has いっカップ. 層, 班 and 例 follow the general rule, which agrees with 一層, 一班 and 一例 in JMdict. That 層 and 班 take いち, に, さん is from 音訳の部屋 ([層](https://hiramatu-hifuka.com/onyak/onyak2/josu-sa.html), [班](https://hiramatu-hifuka.com/onyak/onyak2/josu-nha.html)). No source had さんぱん for 3班.
- 対 is つい for pairs. Before a number, 多, 少数 or 反対 it is たい, as in scores. Of 277 uses in the stored texts, 4 are wrong: 七対, a hand in mahjong, and 3 where 対 is "against", such as レベル4対汚染処理部隊.
- 四足 is しそく (four-legged) in the stored texts, not four pairs.
- Left to Sudachi: 二三日 (two or three days), which `parse_number` takes for 23; 分 read ぶん, as in 三分の一; 組 after 年, a school class.
- Not covered: 2、3日, decimals, 世代, 車両 and パターン (no source found), and counters that Sudachi takes for a name, such as 三本 on its own.
- The "!" check still skips numbers. Comparing them was tried on 2026-12-29 and dropped: of 7,500 sentences 21 would get a new "!", 12 of them for a mistake of the voice, and none in the saved lessons.
