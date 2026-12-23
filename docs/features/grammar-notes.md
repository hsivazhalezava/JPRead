# Grammar notes

Goal: lessons have some new grammar, which is easy to find in the text, explained with examples, and not explained again once it is known.
Areas: [pipeline](../areas/pipeline.md), [level](../areas/level.md), [api-data](../areas/api-data.md), [ui](../areas/ui.md).

## Behaviour

**Highlight in Read**
- A "Grammar" switch in the toolbar, on at first. It marks the phrase of each note with a soft background. The phrase is the pattern and the one to three words needed to see how it works, not the whole clause. A lesson without notes has no switch.
- The mark looks different from the current sentence and from the line under words, in both themes.
- A click on a word still opens its card. If the word is in a marked phrase, the card has a line with the pattern, which opens the note in the side column. The line is there with the switch off too. This also works by keyboard.
- Lessons that exist already have it too, because every note stores its exact phrase. If a phrase is in the sentence twice, the first one is marked.

**More notes and examples**
- An open note shows the clause of the text that its phrase is in, from comma to comma, with the phrase marked. Code finds it, so lessons that exist already have it too.
- 4 to 6 notes per lesson. A short text can have fewer.
- Each note has two short example sentences with English, written in the same request as the translation. They have furigana, and the pattern is highlighted in them.
- Code drops an example with a word above the target level, without the phrase it is meant to show, without English, or that is a sentence of the lesson. Words of the pattern itself may be above the level, such as 疑い in 〜疑いがある: 5 of 50 stored patterns have such a word. Words without a JLPT level are allowed, as in the lesson (D17). A note may end up with one example or none.
- The app says that the examples are written by a model.
- Lessons that exist already get no examples.

**Known grammar**
- "I know this" on an open note adds its pattern to a list. The button then says "Known", and pressing it again undoes it. A known note says "Known" on its closed row too. It stays in the lesson and marked in the text, because only later lessons change.
- A note in another spelling of a known pattern is known too. Undoing it there removes the stored pattern.
- The Words & Grammar page has the tabs "Saved words" and "Known grammar". Patterns can be removed there, with undo.
- Later lessons do not explain these patterns. The prompt names them, and code drops a note that still has one.
- A known pattern passes the level check, whatever its level. "Why?" and "How it was made" name the known patterns that were not counted, and the estimated level does not use the list.
- The model writes the same pattern in several ways, such as 〜によると and 〜によると / 〜によれば. Compare them without 〜 and spaces, and compare each part around a slash. One equal part is enough.
- Everything else counts, because a wrong match hides new grammar, and a missed one only shows a note again. So 〜のに and 〜に are different, and so are 〜の疑いがある and 〜疑いがある. A comment in brackets counts too: 〜上で (when doing) is not 〜上で (after).
- Only patterns of a lesson's notes can be added, and none from Tadoku books. Another spelling of a known pattern adds nothing.
- When the list is empty, the prompt has no line about it.

**Some grammar above the level**
- Now one pattern above the target sends a draft back, and the simplifier is told to use none. In the 17 lessons of 2026-12-22 the check found none in any of the 18 drafts it read, so either the lessons have no new grammar or the check misses it.
- Up to 2 different patterns per lesson may come from the next level up (`stretch_grammar` in `config.yaml`), and none from two or more levels up. Known grammar does not count.
- The simplifier prompts say that up to 2 such patterns may stay where the source uses them. Changing only the check would do nothing.
- Each of these patterns always gets a note.

## Steps

- [x] 1. Highlight and switch in Read, and the line in the word card. Frontend only
- [x] 2. More notes, and examples: prompt, schema, checks, furigana
- [x] 3. Clause of the text and examples in the Grammar tab
- [x] 4. Table `known_grammar`, its endpoints, the filter in the translator and the level check, and the lines in "Why?" and "How it was made"
- [x] 5. "I know this" on a note, and the list on the Words page
- [ ] 6. Grammar check set ([evaluation sets](evaluation-sets.md)), run by the owner. If the check misses grammar above the level, fix its prompt first
- [ ] 7. The allowance: level check, the three simplifier prompts, and the patterns that need a note sent to the translator

## Acceptance criteria

- [x] The highlight works on a lesson made before this feature, by keyboard and in both themes, with text contrast of WCAG AA
- [x] A test: an example with a word above the target level is dropped, and the note stays
- [x] A test: a known pattern is dropped in each of the spellings above, and the pairs that are different stay
- [x] A test: a draft whose only problem is a known pattern above the target passes. Evaluations do not read the list
- [x] Tests: marking a note and undoing it works by keyboard, a failed request shows its error, and a note in another spelling of a known pattern shows as known
- [x] A test: a pattern can be removed on the Words page, and undo brings it back
- [x] The owner has looked at both screens in both themes, and a new lesson has no note on a known pattern
- [ ] A test: 2 patterns from the next level pass, a third one fails, and so does one that is two levels up
- [ ] The owner has compared `simplifier` and `simplifier_scp` with their baselines. They do not measure grammar, only that nothing else got worse. The prompt for pasted texts has no set (D36)
- [x] Old lessons and unfinished runs without examples still open and resume
- [x] The longest lesson part stays under the output limit of Flash-Lite with the longer answer
- [x] The owner has read the notes and examples of 3 new lessons and accepts them. The translator prompt has no evaluation set (D41)
