# Sync lessons

Goal: bring saved lessons up to date with what code works out now, such as the part of speech, without a request to a model.
Areas: [level](../areas/level.md), [api-data](../areas/api-data.md), [ui](../areas/ui.md), [app](../areas/app.md).

## Behaviour

- `digest sync` goes through all saved lessons. `digest sync --dry-run` only says what would change.
- The words of every sentence and grammar example are worked out again from the Japanese text: split, reading, furigana, level, part of speech, content word. All of them are replaced, not only the missing ones, so changes to the word list or the furigana code reach old lessons too.
- A glossary entry takes the reading and level of its word in the text. Which words are in the glossary, and their meanings, do not change.
- Nothing else changes: text, translation, grammar notes, audio, estimated level, date, progress, rating and feedback. The estimated level stays because it records how the lesson was graded.
- A lesson is saved only if something changed, so a second run changes nothing.
- It prints a line for each lesson with the number of changes by field, then a total. If a lesson fails, it is left as it was, the others are still done, and the exit code is 1.
- Tadoku books are skipped, because they have no words.
- It is run by hand, after a change to the code or the word list. There is no button and no automatic start.
- Without the word list it stops before it changes anything.

What needs a model is for [remake lessons](remake-lessons.md). Audio has `digest speech`.

Checked on 2026-12-28 with the 9 text lessons saved by then, 3841 words: all sentences split as before. The part of speech is missing everywhere, `is_content_word` changes for 860 words in the 5 oldest lessons, and 50 readings change (katakana words stored in hiragana). No level, furigana or dictionary form changes.

The other stored fields were compared with the current models and code the same day, and nothing else is missing or out of date: glossary, dictionary meanings, credits, attribution, audio, grammar notes, the models of each run, and the saved and known words. Empty fields there are meant to be empty. Not checked: whether the voice still reads each sentence like the furigana (`check_reading`), which needs VOICEVOX, and whether the grammar examples would pass today's checks. One lesson has the old name of `is_content_word`, `graded`, which goes away when the lesson is saved.

## Steps

- [ ] 1. `digest sync` with `--dry-run`, and the command in `CLAUDE.md`
- [ ] 2. The owner backs up `data/digest.sqlite` and syncs the real lessons
- [ ] 3. Remove what is there only for older lessons. The defaults in `LessonToken` stay, because a stopped run can have words without the new fields in its checkpoint
  - The glossary check in `countsAsHard` (`WordCard.tsx`) and its rule in [ui](../areas/ui.md)
  - Comparing readings without the difference between the kana: `sameReading` (`utils/kana.ts`), the same in `route_helpers.py`, and its rule in [api-data](../areas/api-data.md). `known.py` keeps its own, because it compares with Sudachi's readings
  - The comments and tests about both

## Acceptance criteria

- [ ] A test: a lesson without part of speech and content words gets them, also in its grammar examples
- [ ] A test: a changed level reaches the words and the glossary, and the meanings stay
- [ ] A test: text, translation, audio, estimated level, date, progress, rating and feedback are the same after a sync
- [ ] A test: a second sync saves nothing, and `--dry-run` never does
- [ ] A test: a book is skipped, and a lesson that fails does not stop the others
- [ ] In the real lessons, the word cards show the part of speech
