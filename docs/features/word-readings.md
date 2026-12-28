# Word readings

Goal: a word that can be read in several ways, such as 市場 (いちば or しじょう), gets the reading that fits its sentence. Today Sudachi decides alone: it reads 魚の市場 as しじょう and このカレーは辛い as つらい.
Areas: [level](../areas/level.md), [speech](../areas/speech.md), [evaluation](../areas/evaluation.md).

Only readings that change the meaning matter here, such as 角 かど and つの, or 種 しゅ and たね. 私 is not one of them: it keeps Sudachi's わたくし. Numbers with counters are in [D45](../areas/speech.md).

**On hold, except step 1**, until `onnxruntime` has a build for Python 3.15. It had none on 2026-12-28 (version 1.32.0). Python 3.14 got its build about four months after its release.

## Behaviour

**何**
- 何 is なに before も, か, を, が and に. Otherwise Sudachi's reading stays. Five of the six words that the model below corrected in the saved lessons were this one.

**The model**
- A small local model, `tsqyomi` (MIT, about 140 MB), picks the reading from the sentence. No request to an LLM, no change to a prompt.
- It comes with `pyopenjtalk-plus`. Its input is the sentence, the place of the word and its possible readings, so it also works with Sudachi alone. The author advises against loading it without the library, so decide this when it can be installed. The library adds about 120 MB.
- It knows about 600 written forms, with conjugated ones such as 開い. All other words keep Sudachi's reading.
- Words after a number are left out: it reads 3月 as げつ and 5日 as にち.
- A reading the author gave in the text wins.
- It runs on every draft, so the level check, known words, glossary and word card all use the same reading. Nothing has to be stored for `digest sync`, which can work the readings out again.

**Using it**
- Furigana, the word card, the word's level and the JMdict meaning follow the reading of that place. In a conjugated word the furigana follows too: 開いて is あいて or ひらいて.
- The glossary has one entry per word and reading, so 市場 can be there twice. Now the glossary, the translator's answer, the JMdict lookup and `ReadText.tsx` find an entry by the word alone.
- The voice says the chosen reading. VOICEVOX prepares the sentence as now, and only the phrase with another reading is replaced, in the engine's accent notation.

## Measured on 2026-12-28

- 60 short sentences with ambiguous words, written for this: Sudachi alone had 27 wrong, with the model 5, of which one was a real error (十分 as ten minutes). `pyopenjtalk-plus` with the model had 2 wrong, both arguable.
- Replacing a word by kana changes how VOICEVOX says it in about 1 of 3 cases (64 of 200), so kana in `Sentence.spoken` is not the way. The accent notation came back unchanged in 40 of 40 sentences.
- JMdict and Sudachi know the right readings. A larger dictionary would not help, because only the choice is wrong.

## Steps

- [ ] 1. The rule for 何
- [ ] 2. About 40 test sentences with the right reading, confirmed by the owner: about 38 with common readings and 2 with rare ones. A score for Sudachi and for the model. Go on only if the model gets at least 85% right, more than Sudachi, and breaks at most 2 that Sudachi had right
- [ ] 3. Furigana and levels use the chosen readings
- [ ] 4. Glossary and word card by word and reading
- [ ] 5. Voice, checked by ear

## Acceptance criteria

- [ ] A test: 何も, 何か, 何を, 何が and 何に are なに, and 何人 and 何で stay as they are
- [ ] The test sentences meet the limits of step 2
- [ ] A test: one text with 市場 read いちば and しじょう keeps both, each with its own furigana, level and glossary entry
- [ ] A test: a word after a number keeps its counter reading
- [ ] In a real lesson, made by the owner, the furigana, the glossary and the audio agree on such a word

## Cases to check

Misread in the saved lessons on 2026-12-29. No rule is decided yet: check them in step 1.

- 宇宙人 was うちゅうにん. Sudachi splits it and reads 人 as にん, also in ブラジル人 and 台湾人. 管理人 is one word and right.
- 超能力者 was ちょうのうりょくもの. Most split words with 者 get しゃ, which is right for 行方不明者 but not for 裏切り者 (うらぎりもの).
- 三碧（ぞうへき） was さんぺき, although the text gives the reading. Sudachi drops up to 4 kana in brackets after a kanji.
- 選手（アメリカ） was one word with せんしゅ over all of it, for the same reason. Here the brackets hold a note, not a reading.
- 今月1日 is にち, not ついたち: the rule for days looks for 月 as a word of its own, so 来月 and 同月 are missed too. 五分五分 is ごふん twice, not ごぶごぶ. Both are from articles, not lessons.

## Open questions

- Words in kana that are several words with the same reading. すすめる in 外で行うことがすすめられます is 勧める (to recommend), but the word card showed the JMdict meaning of 進める (to advance), in lesson 7aa116cdc231 of 2026-12-23. The model does not help, because the readings do not differ. The level of such a word is a guess too (D5).
- Pairs that JMdict has as one word, such as 描く (えがく, かく), stay with Sudachi if the model does not know them.
