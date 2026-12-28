# Word forms

Goal: a verb or adjective is one word with its endings, and its card says which form it is. Today 急いで is a card for 急ぐ and another for で, and neither says that it is a te-form.
Areas: [level](../areas/level.md), [api-data](../areas/api-data.md), [ui](../areas/ui.md).

## Behaviour

- In the text, a verb or adjective and what is attached to it are one word to hover or click: 急いで, しました, 高くなかった, 読んでいる.
- Attached are auxiliaries, the particles that make a form (て, で, ば), and helper verbs and suffixes such as いる, しまう, すぎる and やすい. Other particles (から, のに, ながら) stay words of their own.
- The card shows the word as written and its reading, then the dictionary form with its part of speech and meaning, then the forms in order. For 食べさせられたくなかった: causative, passive or potential, want to, negative, past.
- Level, Save word and "I know this" belong to the dictionary form, as now.
- The form names and their short English explanations come from a fixed table in code. No request to a model.
- Levels, the grader, the glossary and known words still work on the separate parts, so no lesson is graded differently.
- Older lessons get it from [sync lessons](sync-lessons.md), so build that first.

## What Sudachi can and cannot tell

Checked on 2026-12-28.

- It gives the conjugation of every verb and adjective, and splits off each ending, so most forms follow from the parts.
- れる and られる can be passive, potential or polite, and it does not say which. The card names the possibilities.
- A short potential such as 読める is a verb of its own, with 読める as its dictionary form. Code would have to recognise it to call it the potential of 読む.
- Spoken short forms are recognised: 読んでる, しちゃった.
- The same ending can be typed in different ways: ない is an adjective in 高くなかった and an auxiliary in 行かない. The table has to go by the words, not by the part of speech alone.

## Steps

- [ ] 1. A list of forms with example sentences, confirmed by the owner. Code that groups the parts and names the forms, tested against the list
- [ ] 2. Store it with each lesson word, for new and synced lessons
- [ ] 3. One word in the text and the new card

## Acceptance criteria

- [ ] A test: every form in the list is named for its example
- [ ] A test: the levels of a text are the same as before
- [ ] A test: a grouped word has one card, with the level, meaning and buttons of its dictionary form
- [ ] A test: a grammar phrase that starts or ends inside a grouped word is still marked and opens its note
- [ ] In a real lesson, the owner finds the forms right

## Open questions

- Is 故障して one word, or 故障 and して? Proposed: two, so that 故障 keeps its own level, meaning and Save word, and して is shown as a form of する.
- Does だ or です after a noun or na-adjective join it? Proposed: no, but だった and でした are one word, shown as the past of だ or です.
- A short potential: its own word, as Sudachi has it, or the potential of the plain verb? The second is more help, but the level and saved words now go by 読める.
- The card for grammar such as なければならない: forms one by one say little. Proposed: leave that to the grammar notes.
