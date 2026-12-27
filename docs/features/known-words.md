# Known words

Goal: a word the learner already knows does not count as hard, whatever its JLPT level.
Areas: [level](../areas/level.md), [pipeline](../areas/pipeline.md), [api-data](../areas/api-data.md), [ui](../areas/ui.md).

## Behaviour

**Marking a word**
- "I know this" is on the word card and in the glossary, for words above the lesson's target level and graded words without a level. So at N1 only words without a level have it, although the glossary has N1 words too.
- Particles, names and other words that are not graded have no level either, and get no button. New lessons mark which words are graded. In lessons that exist already, a word without a level has the button only if it is in the glossary.
- On the card and in the glossary, Save word and I know this are two icon buttons side by side, as in the design. If one fails, a popup over the text names the word and offers to try again.
- The card belongs to the word and reading in the text. A glossary entry with the same spelling but another reading is not used.
- Known and saved words are independent lists, and a word can be in both, for example to refresh it. Marking or removing a word in one does not change the other. The known words are a filter for the app, not a list to study, so they have no CSV export.
- The Words page gets a third tab, "Known words", with the same search, table and undo as the saved words.
- As with saved words, only words of a lesson are accepted, and none from Tadoku books.

**Later lessons**
- Known words are matched by dictionary form and reading together. Katakana and hiragana readings are the same.
- A known word also covers another spelling with the same reading and the same normalized form in Sudachi, if that spelling has no kanji that the known one does not have. 子供 covers 子ども, but 子ども does not cover 子供. 測る does not cover 計る, although Sudachi normalizes both to 測る.
- The reading is the one Sudachi gives, and it can be wrong: 種 in 種をまく is read しゅ. That is left to [word readings](word-readings.md).
- A form with a reading of its own is another word: 使う does not cover 使える.
- A compound is known only if it was marked itself. Knowing its parts is not enough, because the meaning can be another one: 手 and 紙 do not give 手紙.
- Level check: a known word counts as easy, also if it has no JLPT level, and its kanji give no warning. It does not use up a place for topic words.
- Rewriting: the prompt names the known words that are in the source part and would count as hard or unlisted, and says to keep them. Without this the model replaces them before the check sees them.
- The glossary leaves them out.
- Examples of grammar notes may use them (`grading/examples.py`).
- The estimated level does not use the list: a text can be "about N2" and still pass at N3. "Why?" and "How it was made" name the known words that were not counted.
- Lessons that exist already do not change.

**Evaluations** never use the list. When no such word is in the text, the prompt is exactly the same as before, so the baselines stay valid.

## Steps

- [x] 1. Table `known_words` and its endpoints: list, add, remove. One form of the reading for saved and known words
- [x] 2. Level check, glossary and the examples of grammar notes. The grade report stores the known words it did not count
- [x] 3. Known words in the three simplifier prompts
- [x] 4. Word card, glossary and the known words on the Words page. The card sends the reading of the word in the text, not the one of a glossary entry with the same spelling
- [ ] 5. "Why?" and "How it was made"

## Acceptance criteria

- [x] A test: a draft that fails because of its hard words passes when they are known, and its estimated level stays the same
- [x] A test: 種 read しゅ is not known because 種 read たね is
- [x] A test: 子供 covers 子ども but not the other way round, and 測る does not cover 計る
- [x] A test: without known words, the rendered prompts are the same as before
- [x] A test: evaluations do not read the list
- [x] Tests: known words are not in the glossary, and an example of a grammar note may have one
- [x] Tests: marking or removing a known word does not change the saved words or the CSV, and removing a saved word does not change the known ones
- [x] Tests: 種 read しゅ and 種 read たね are stored as two words, and a katakana word is one word, whichever kana its reading has
- [x] Tests: a word can be marked and unmarked by keyboard on the card and in the glossary, and removed on the Words page with undo
- [ ] In a real lesson, made by the owner, a known hard word from the source is still in the text
