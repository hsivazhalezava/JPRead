# Word readings

Goal: a word that can be read in several ways, such as 市場 (いちば or しじょう), gets the reading that fits its sentence. Today Sudachi decides alone: it reads 魚の市場 as しじょう and このカレーは辛い as つらい.
Areas: [level](../areas/level.md), [speech](../areas/speech.md), [evaluation](../areas/evaluation.md).

Only readings that change the meaning matter here, such as 角 かど and つの, or 種 しゅ and たね. 私 is not one of them: it keeps Sudachi's わたくし. Numbers with counters are in [D45](../areas/speech.md).

**Steps 4 to 7 are on hold** until `onnxruntime` has a build for Python 3.15. It had none on 2026-12-28 (version 1.32.0). Python 3.14 got its build about four months after its release.

## Behaviour

**何**
- 何 as a word of its own is なに. It is なん before a particle or auxiliary that starts with a sound of the た, だ or な row (と, で, の, だ, です, なら), except に, and before a counter or number. Adapted from [Wasabi](https://wasabi-jpn.com/magazine/japanese-lessons/how-to-identify-the-proper-pronunciation-of-nani-nan/), which has なん before に too.
- Before a suffix it stays as Sudachi reads it: 何らか is なんらか. So do words that Sudachi has with 何 in them, such as 何人, 何色 and 何者. 何にも is なんにも there. なににも is right too.
- 何じゃ and 何ぞ are なん too. No rule for 何やねん: it is rare and gets なに.
- The voice follows the same rule. VOICEVOX says なに almost everywhere, also in 何の and 何ですか. The phrase is corrected in its accent notation, and only sentences with 何 get a new cache key.

**1日**
- ついたち also after a word for a month: 今月, 来月, 先月, 同月, 翌月, 前月, 当月, 本月, 毎月, 正月. After 月 only if it is read がつ, so 月1日だけ (one day a month) is いちにち.
- 今月1日だけ休む (one day this month) is wrong then. It is not in the stored texts.

**Brackets**
- Brackets are text of their own, so 選手（アメリカ） is not one word. Sudachi's plugin that joins up to 4 kana in brackets to the word before is off.
- Hiragana in brackets after a kanji does not count as a word for the level.
- Not built yet (step 3): a reading by the author becomes the furigana of its word. Ruby readings of SCP works are stored marked (`digest/text.py`), so they are certain. For plain brackets, the kana must be a reading that the dictionary has for the word, or one that can be put together from the readings of its kanji. Others, such as 彼（ら） and 管理官（ぼく）, are left alone. The voice says a reading once, and says a note.

**The model**
- A small local model, `tsqyomi` (MIT, about 140 MB), picks the reading from the sentence. No request to an LLM, no change to a prompt.
- It comes with `pyopenjtalk-plus`. Its input is the sentence, the place of the word and its possible readings, so it also works with Sudachi alone. The author advises against loading it without the library, so decide this when it can be installed. The library adds about 120 MB.
- It knows about 600 written forms, with conjugated ones such as 開い. All other words keep Sudachi's reading.
- Words after a number are left out: it reads 3月 as げつ and 5日 as にち.
- A reading the author gave in the text wins (step 3).
- It runs on every draft, so the level check, known words, glossary and word card all use the same reading. Nothing has to be stored for `digest sync`, which can work the readings out again.

**Using it**
- Furigana, the word card, the word's level and the JMdict meaning follow the reading of that place. In a conjugated word the furigana follows too: 開いて is あいて or ひらいて.
- The glossary has one entry per word and reading, so 市場 can be there twice. Now the glossary, the translator's answer, the JMdict lookup and `ReadText.tsx` find an entry by the word alone.
- The voice says the chosen reading. VOICEVOX prepares the sentence as now, and only the phrase with another reading is replaced, in the engine's accent notation.

## Measured on 2026-12-28

- 60 short sentences with ambiguous words, written for this: Sudachi alone had 27 wrong, with the model 5, of which one was a real error (十分 as ten minutes). `pyopenjtalk-plus` with the model had 2 wrong, both arguable.
- Replacing a word by kana changes how VOICEVOX says it in about 1 of 3 cases (64 of 200), so kana in `Sentence.spoken` is not the way. The accent notation came back unchanged in 40 of 40 sentences.
- JMdict and Sudachi know the right readings. A larger dictionary would not help, because only the choice is wrong.
- VOICEVOX and the rule for 何, on 1,330 phrases from the stored texts: they agreed on 1,028, and on 1,293 after the correction in the accent notation. Entries in the engine's user dictionary do not work: with a priority high enough to have an effect, 何の話 became なんのばなし and 幾何の本 いくなんのほん.
- If the voice gets the kanji without the brackets, it can still ignore the author: it said 31 of 293 readings differently, mostly names, and 角（かど） as かく. So compare what it says with the reading, and not only what Sudachi reads.
- 541 plain brackets with hiragana after a kanji in the stored texts: the check accepts 396 as readings. The 145 others are notes and unusual readings, such as 時空（とき）.

## Steps

- [x] 1. 何, in the furigana and the voice, and 1日
- [x] 2. Brackets are not part of the word before, and hiragana in them is not a word for the level
- [ ] 3. The readings of the author, in the furigana and the voice
- [ ] 4. About 40 test sentences with the right reading, confirmed by the owner: about 38 with common readings and 2 with rare ones. A score for Sudachi and for the model. Go on only if the model gets at least 85% right, more than Sudachi, and breaks at most 2 that Sudachi had right
- [ ] 5. Furigana and levels use the chosen readings
- [ ] 6. Glossary and word card by word and reading
- [ ] 7. Voice of the other words, checked by ear

## Acceptance criteria

- [x] A test: 何も, 何か, 何を, 何が, 何に, 何味 and 何 before a verb or at the end are なに. 何の, 何で, 何です, 何と, 何じゃ, 何ぞ and 何層 are なん. 何人, 何か月 and 何らか stay as they are
- [x] A test: 1日 is ついたち after 3月 and 今月, and not in 月1日だけ or 1か月1日
- [x] A test: the voice gets the corrected phrase, and audio of sentences without 何 keeps its cache key
- [ ] In the saved lessons, after `digest sync` and `digest speech`, 何 has the right furigana and sound, checked by the owner
- [x] A test: 選手（アメリカ） is not one word, and 真摯（しんし） and 彼（ら） have no extra word for the level
- [ ] A test: 渋谷（しぶたに） is read しぶたに, also by the voice, which says it once. 彼（ら） keeps かれ, and the voice says ら
- [ ] The test sentences meet the limits of step 4
- [ ] A test: one text with 市場 read いちば and しじょう keeps both, each with its own furigana, level and glossary entry
- [ ] A test: a word after a number keeps its counter reading
- [ ] In a real lesson, made by the owner, the furigana, the glossary and the audio agree on such a word

## Open questions

- Words in kana that are several words with the same reading. すすめる in 外で行うことがすすめられます is 勧める (to recommend), but the word card showed the JMdict meaning of 進める (to advance), in lesson 7aa116cdc231 of 2026-12-23. The model does not help, because the readings do not differ. The level of such a word is a guess too (D5).
- Pairs that JMdict has as one word, such as 描く (えがく, かく), stay with Sudachi if the model does not know them.
