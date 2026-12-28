# Word readings

Goal: a word that can be read in several ways, such as 市場 (いちば or しじょう), gets the reading that fits its sentence. Today Sudachi decides alone: it reads 魚の市場 as しじょう and このカレーは辛い as つらい.
Areas: [level](../areas/level.md), [pipeline](../areas/pipeline.md), [speech](../areas/speech.md), [evaluation](../areas/evaluation.md).

The 16 lessons saved by 2026-12-22 have about 10 such words each, counting repeats. Almost half are 年, 月 and 日.

## Behaviour

**Where a reading belongs**
- A chosen reading belongs to one place in one text: this word, in this sentence, of the draft that became the lesson. The same word can have another reading in the next sentence.
- It is stored with that lesson only. It never becomes a rule for the word, and it is not used for other drafts, other lessons or the word list.
- Lessons that exist already do not change.
- `digest sync` ([api-data](../areas/api-data.md)) works out the words again, so it must know which readings were chosen and keep them.

**Finding the words**
- Code marks a word if JMdict has its spelling in separate entries with different readings. Two readings in one entry are the same word and are not a question. Rare and outdated readings are skipped.
- JMdict decides, not the JLPT word list, which has only にんき for 人気 and not ひとけ.
- Dates and counters are left to code. A reading the author gave in the text wins.
- 私 is わたし unless the author gave another reading. Sudachi says わたくし.

**Choosing the reading**
- The translator gets the marked words of the chosen draft in its usual request, each with its sentence number and the possible readings with a short meaning. It picks one for each. There is no extra request.
- Code accepts only a reading that was offered. For a missing or other answer it keeps Sudachi's reading, without a repair.
- When no word is marked, the prompt is the same as without this feature.

**Using it, in that lesson**
- Furigana, the word card, the word's level and the JMdict meaning follow the reading of that place. In a conjugated word the furigana follows too: 開いて is あいて or ひらいて.
- The glossary has one entry per word and reading, so 市場 can be there twice. The word card finds its entry by both.
- The glossary words are picked before the request. A marked word is sent if any of its readings is above the target level, and dropped afterwards if the chosen one is not.
- The voice gets the chosen reading in kana through `Sentence.spoken`, only where the engine would read the word differently.

**Level check**
- It runs on every draft, before the translator, so it does not know the readings. A marked word counts with the easiest level of its possible readings, so that a wrong guess cannot reject a draft. The cost: a hard reading, such as 側 read そば, sometimes passes.

## Steps

- [ ] 1. About 40 test sentences with the right reading, confirmed by the owner, with both readings of each word. A test set in `evals/` that scores Sudachi without requests
- [ ] 2. Find the marked words and their possible readings, and the default for 私
- [ ] 3. The translator prompt and its answer, and the set for the model. The owner runs it. Go on only if the model is clearly better than Sudachi
- [ ] 4. Furigana, levels, glossary and word card use the chosen readings
- [ ] 5. Level check with the easiest level
- [ ] 6. Voice

## Acceptance criteria

- [ ] The set shows fewer wrong readings with the model than with Sudachi
- [ ] A test: one text with 市場 read いちば and しじょう keeps both, each with its own furigana, level and glossary entry
- [ ] A test: a reading chosen in one lesson does not change another lesson with the same word
- [ ] A test: an answer that was not offered is ignored, and Sudachi's reading stays
- [ ] A test: a draft is not rejected because of a hard reading when the word has an easier one
- [ ] A test: without marked words, the rendered translator prompt is the same as before
- [ ] In a real lesson, made by the owner, the furigana, the glossary and the audio agree on a marked word

## Open questions

- Words in kana that are several words with the same reading. すすめる in 外で行うことがすすめられます is 勧める (to recommend), but the word card showed the JMdict meaning of 進める (to advance), in lesson 7aa116cdc231 of 2026-12-23. The rule under "Finding the words" misses them, because the readings do not differ. The translator could pick the entry in the same way as a reading. The level of such a word is a guess too (D5).
- Does kana in place of kanji give the voice a worse accent or wrong word borders? Check by ear in step 6. If so, leave the audio as it is and rely on the "check reading" marker.
- Does the longer request make the translations worse? No set measures the translator, so compare a few lessons by hand in step 3.
