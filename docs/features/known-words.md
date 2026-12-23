# Known words

Goal: a word the learner already knows does not count as hard, whatever its JLPT level.
Areas: [level](../areas/level.md), [pipeline](../areas/pipeline.md), [api-data](../areas/api-data.md), [ui](../areas/ui.md).

Start after the new JLPT word list is committed: both change `digest/grading/`.

## Behaviour

**Marking a word**
- "I know this" is on the word card and in the glossary, for words above the lesson's target level and words without a level. At N1 it is on every glossary word.
- A known word leaves the saved words, so that the Anki export has only words to learn. Undo brings it back.
- The Words page has a second list, "Known", where words can be found and removed.
- As with saved words, only words of a lesson are accepted, and none from Tadoku books.

**Later lessons**
- Known words are matched by dictionary form and reading together. A compound is still judged by its parts, and a known part counts as easy.
- Level check: a known word counts as easy, also if it has no JLPT level, and its kanji give no warning. It does not use up a place for topic words.
- Rewriting: the prompt names the known words that are in the source part and says to keep them. Without this the model replaces them before the check sees them.
- The glossary leaves them out.
- Examples of grammar notes may use them (`grading/examples.py`).
- The estimated level does not use the list: a text can be "about N2" and still pass at N3. "Why?" and "How it was made" name the known words that were not counted.
- Lessons that exist already do not change.

**Evaluations** never use the list. When no known word is in the text, the prompt is exactly the same as before, so the baselines stay valid.

## Steps

- [ ] 1. Table `known_words` and its endpoints: list, add (which removes the saved word), remove
- [ ] 2. Level check, glossary and the examples of grammar notes. The grade report stores the known words it did not count
- [ ] 3. Known words in the three simplifier prompts
- [ ] 4. Word card, glossary and the Known list on the Words page
- [ ] 5. "Why?" and "How it was made"

## Acceptance criteria

- [ ] A test: a draft that fails because of its hard words passes when they are known, and its estimated level stays the same
- [ ] A test: 種 read しゅ is not known because 種 read たね is
- [ ] A test: without known words, the rendered prompts are the same as before
- [ ] A test: evaluations do not read the list
- [ ] Marking a saved word as known removes it from the CSV, and undo brings it back
- [ ] In a real lesson, made by the owner, a known hard word from the source is still in the text
