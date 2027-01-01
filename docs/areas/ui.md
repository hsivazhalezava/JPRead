# Screens and learning flow

Code: `frontend/`, with its own rules in `frontend/CLAUDE.md`. The design is in [design/HANDOFF.md](../design/HANDOFF.md); where the app differs from it on purpose is in D40.

## Daily experience

1. The learner opens the app and presses "Make today's lesson", or today's lesson is already there. Generation shows its progress.
2. **Listen:** text hidden, play all or sentence by sentence, speed 0.75x / 1x / 1.25x.
3. **Read:** text shown, furigana on/off, hover over or click a word for a small card with its reading and meaning, current sentence highlighted.
4. **Translate:** the learner types an English translation for each sentence. The reference English stays hidden until they press "Reveal" or "Reveal all references".
5. **Coach feedback:** the coach comments on the meaning and on how close the translation is to the sentence, stricter at N2 and N1 (D35).
6. **Words:** add unknown words to your word list, and export it as CSV for Anki or another memorisation app.
7. **Rate (optional):** "too easy", "right" or "too hard". The screen says this is data for development (evaluation and quality), and that it does not change the lessons or the level.

Tadoku lessons use a shorter flow: listen and read only ([sources.md](sources.md)).

The learner chooses the source of each lesson on the Today screen. An unfinished multi-part text is continued by the next lesson from its source.

## Screens

- **Today:** lesson with Listen, Read and Translate steps
- **Library:** a form to paste text, and all lessons in sections that can be collapsed: Done, Unfinished (New or Started), Outdated lessons (those that a remake replaced, with a link to it) and Stopped while being made. The last two are collapsed at first (owner, 2026-12-29). Search and filters apply to all of them. A lesson reopens at the last step (D16). The × of a lesson opens a dialog that asks before deleting its whole text ([api-data.md](api-data.md)). A stopped one has Resume, or Try again after a temporary failure, and its title opens How it was made (D26)
- **Words & Grammar:** three tabs. Saved words: remove a word, export CSV. Known words: remove a word. Known grammar: remove a pattern
- **Settings:** level, voice, content exclusions, monthly spending limit, remaining LLM requests
- **How it was made:** per lesson except Tadoku books, which no model touches, shows the steps as a graph with a row for each draft, what the checks found in each draft, the requests and a Langfuse link. This is the portfolio screen.

Use a Japanese-capable font stack, `<ruby>` for furigana, and full keyboard control of the player. The layout is for desktop; a phone layout comes later (D27).

**Remake lesson.** The button is in the lesson details, and opens a panel with the level, the profile and the models of each step, now and when the lesson was made. The rules are in [pipeline.md](pipeline.md#remakes).

- A profile that cannot be used can still be selected. The panel then says why, and the remake cannot be started.
- An outdated lesson has the label "Outdated" and a link to the newer lesson in its details, in place of the button.
- Today shows a remake only while it runs. If it stops then, the Library opens with the stopped lessons not collapsed, because the reason is there.

**Grammar in Read.** A "Highlight grammar" switch in the toolbar, on at first, marks the phrase of each note in the text. The mark looks different from the current sentence. A lesson without notes has no switch. The card of a word in a marked phrase has a line that opens the note, also with the switch off.

- An open note shows its clause of the text, from comma to comma. Code finds it. If the phrase is in the sentence twice, the first one is marked.
- "I know this" on a note adds its pattern to the known ones, and pressing it again undoes it. The note stays in the lesson and marked in the text, because only later lessons change (D43).

**Words in Read.** The word card and the glossary have two icon buttons: Save word and "I know this". If one fails, a popup over the text names the word and offers to try again.

- "I know this" is only on words that count as hard: above the lesson's target level, or without a level. Particles, names and numbers have no level either, and do not get it. So at N1 only words without a level have it, although the glossary has N1 words too.
- A word and its endings are one button: 作られました. Its card is like a dictionary entry: the dictionary form with its reading and meaning, and under a line the word as written and its forms. It has only one reading, because the text shows that of the written word. The rules are in [D46](level.md#d46-word-forms).
- The card floats over the page (CSS anchor positioning), so the window limits its size, not the text panel. The open card is outside the text, because inside it could change where the lines break. It opens below the word if the largest card fits above the player, and otherwise on the side with more room.
- A grammar phrase that begins or ends inside such a word marks the whole word in the text. In the grammar notes the mark fits the phrase more closely, because nothing is clicked there.
- The card names the part of speech, from Sudachi (`tokeniser.py`), so it can differ from a textbook: 必要 is a noun, except in 必要な. そう and よう count as auxiliaries, and だ and です are the copula.
- A particle, auxiliary or copula is grammar, not a word to learn. Its card has no level and no buttons, and no reading, because the word already shows it (owner, 2026-12-28).
- The card belongs to the word and reading in the text. A glossary entry with the same spelling but another reading is not used.
- Lessons that exist already do not change when a word is marked (D44).

## Rules from the design work

- Colours, fonts, font sizes, spacing and radii come from `frontend/src/styles/tokens.css`. `pnpm lint` fails otherwise.
- Every screen has its loading, empty and error states.
- Everything works by keyboard alone, and text contrast meets WCAG AA in both themes.
- A verdict is always written in words, never shown by colour alone.
- Left and Right belong to the player, except while a book has the focus. There they turn the pages. Page Up and Page Down turn them from anywhere.
- "How it was made" has no total time, because the time between start and end includes pauses.
- Look at a changed screen in a browser at 1920 x 1080, in both themes, with real lessons. Do not make lessons or ask for coach feedback to check a screen: both use quota. Show states that are hard to reach, such as paused or failed, with mocked responses.

## Decisions

### D25, D27. Design direction

- The direction is "A, Paper", in [design/HANDOFF.md](../design/HANDOFF.md). The current version is v3 (D40).
- No phone layout for now.
- The lesson title is the original Japanese one.
- "How it was made" shows only data that is stored, with nothing estimated. Tadoku books have no such page, because no model is used.

### D39. Tokens, theme, fonts and the PDF library

- `frontend/src/styles/tokens.css` is the only file with raw colours, fonts, font sizes, spacing and radii. Stylelint (`frontend/stylelint.config.js`) checks the other CSS files as part of `pnpm lint`, also for token names that do not exist. Each colour is one `light-dark()` value, so a theme cannot miss one.
- The theme follows the system until it is switched, and is kept in the browser, not in the backend settings. Switching back to the system's theme follows the system again.
- The dark theme is a soft brown with dimmed text, about 9.6:1. This contrast works better for people with eye issues than the 14:1 of the near-black mockups, where bright text can seem to blur. Keep it under about 10:1 for body text, and at least 4.5:1 for all text, also furigana on the highlighted sentence.
- Literata comes from `@fontsource-variable/literata` (OFL 1.1) and is served by the app. Japanese uses the system's fonts: Noto Sans JP would add many files, and a Mac shows Hiragino anyway.
- `pdfjs-dist` for the Tadoku reader. `react-pdf` wraps it with 8 more packages and no controls of its own, EmbedPDF loads a WebAssembly engine of about 2.7 MB (its developer's figure), and page images from the backend need a cache and blur when zoomed.
- pdf.js needs data files beside its code: without the character maps, some Japanese text in the books is missing. Vite adds them to the build from the package (`pdfBook.ts`), and the browser fetches only those that a book asks for.
- Finish and rating stay at the end of the last step: Tadoku books have no rating, and the backend stores the steps.

### D40. The design and where the app differs

- The design decides how the UI looks and behaves, also where it differs from these docs. The app wins on facts, licences and data it does not have. `design/` is kept as delivered, so that a new version can replace it. All screens follow v3. What it shows of planned features, such as the scheduler, comes with those features.
- The target is a 1920 x 1080 desktop window. Library, Words & Grammar and Settings use `--width-page-wide`. The lesson, Today, How it was made and Tadoku screens fill the window, and long content scrolls in its own panel.
- The original text is offered at every level, not only from N3 up.
- The Library loads every lesson once, and searches, filters and pages in the browser. The level filter goes by the level that is shown, not the target. A lesson without an estimated level, such as a stopped one, is found by its target. `source` and `level` of `GET /api/lessons` stay in the API but the app does not use them.

Where the app differs on purpose:

- Credits come from `attribution` in the API, never a fixed text. `LessonFooter` only shortens it: a licence name becomes the link to the licence, and the address of the original is replaced by a short link after the text. That link says "Original text on ..." for every source (owner, 2026-12-27). Links without an address in the mockups have one in the app.
- The lesson bar has the colour of the player bar, and the open details have a tint, so that they are not taken for one block (owner, 2026-12-27). In the mockups all of it has the page background.
- The remake panel is as wide as the one for pasting, because the model names do not fit the 760px of the mockup (owner, 2026-12-29). It also has the profile, which the mockup does not. Its table of models leaves out the steps that a remake skips.
- Outdated lessons and stopped lessons are collapsed at first. In the mockup all sections are open.
- In the graph of a remake, the skipped steps say "Skipped". Their details give the reason.
- Level and rating are real radio inputs that look like buttons.
- The player's keys work anywhere on the page, except where the learner types and while a dialog is open (`usePlayerKeys`). After a click in a book, Left and Right turn its pages instead of moving the narration (owner, 2026-12-27). Zoomed pages that have the focus and are wider than the window scroll instead.
- The player bar is hidden at first in Read and Translate, also for a book, for more room (owner, 2026-12-29). The mockup always shows it. A button in the left margin, where it covers no text, shows and hides it. The choice lasts while the lesson is open. A narration that cannot be loaded brings the bar back, so that its message is seen.
- A Tadoku book is shown with the JLPT level that Tadoku gives for it ("about N4"). Level 0 has none, so it keeps its own name.
- A book keeps its page list and zoom buttons from before v3, with zoom up to 200% in steps of 25% and no "Fit to window" (owner, 2026-12-27). Zoom and full screen are on the left, as in the mockup.
- A book can be read on the full screen, which the mockup does not have. The player is not shown there, but plays on, and Space, - and + still work.
- A book's player does not name the narrator, as the mockup does, because the API does not say who it is. The people named on the book's page are in the credits.
- The adapted text can have fewer or more paragraphs than the original (6 of 14 lessons on 2026-12-20). They are side by side only if the number is the same. The original is not called "unchanged": the app takes it out of the page and may mark readings in it.
- The mockups say that a pasted text goes to Google Gemini's free tier. The app keeps its own text, because `lite` is for development only and lessons are made with `main` (owner, 2026-12-27). [Private texts use main](../features/private-main.md) will change it.
- A paste is "about N sentences": the app splits the text itself.
- Setup names the path of the JLPT word list, `data/jlpt/jlpt_vocab.csv`, and has no link to it, because the list is not published.
- In Translate, the count, feedback and references stay in the side column after the lesson is finished. Only the finish part at its end changes.
- In "Why?", the note about a text that is harder for others does not say that the known words made it fit, as the mockup does. The estimate can also come from the grammar.
- The lists in Words & Grammar have pages, and the credit for JMdict under them. The mockup has neither. Undo is where Remove was, not beside the text, and an empty list has no line above it.
- If the coach fails, the message does not say that it did not answer, as the mockup does. The guardrail (D35) can also stop a request, so the raw error gives the reason.
- In the Library, a stopped lesson shows its target level as "N3", not "~N3", because its level was not estimated. Choosing a status hides stopped lessons, which in the mockup stay.
- In the Library, stopped lessons have no ×, which the mockup has (owner, 2026-12-28). The dialog for deleting is not in the design. While a lesson is being made, the server refuses to delete, and the dialog shows its message. The app does not keep track of that itself, because only Today follows a run, and a run can also be started from the CLI.
- The Library says that Try again goes on from the last finished step. The mockup says it starts from the beginning, but both buttons continue from the checkpoint.
- The Library tables have pages, which the mockup leaves out. A table without a pager has no line under its last row, because the next section starts with one (owner, 2026-12-28).
- On Today too, Try again goes on from the last finished step. If the article was the problem, the server picks another one.
- Today says at which step a lesson failed, and shows the raw error. It does not guess a cause in words, as the mockup does.
- The setup replaces the start texts only while the chosen source needs something, and the source can still be changed, because Tadoku books need no setup.
- Two buttons of the mockup are left out for now, because both need an endpoint (owner, 2026-12-27). Instead of "Discard the rest of this text" there is "Paste a different text", which keeps the waiting one for later. Instead of "Try again" for a failed setup download, the screen says to restart the app.
- While a lesson is made, "All messages" under the steps has the server's messages. The mockup has no such list.
- If audio cannot be made, Listen says "The audio could not be made" and shows the raw error. The mockup says that the voice service is not answering, but the same error is also sent for other problems.
- The server picks the draft for the last fidelity check. If that is not the newest draft, the app does not know which one it is until the check is done, so no draft is marked as being checked.
- In How it was made, the draft that is being written has a row in the graph too. If a run stopped before the server picked a draft for the last fidelity check, no step is marked in the graph, and the message at the top says where it stopped.
- The graph gets narrower with the window, down to 80rem. The mockup has a fixed width, which does not fit a window narrower than 1920 (owner, 2026-12-27).
- The graph shows a model only for steps that made requests. The mockup names one for every step.
- A draft that failed the fact check has a card with the reasons, and the level card also lists known words and grammar that were not counted. The mockup has neither.
- "Original and final" scrolls as one, with the paragraphs side by side, not as two separate columns.
- A Tadoku book that stopped has only its two steps, without the graph of drafts.
- While VOICEVOX is off, Settings shows the style number of the chosen voice, because only VOICEVOX knows its name. There is no raw error: it is enough to see that the service is off (owner, 2026-12-27).

### D16. Learning loop

- No spaced review in the app. Saved words are exported as CSV for Anki or another app. The file has words, readings and meanings but no source sentence, so that no article text is exported. An import with the `anki` library was checked (2026-12-19): the `#` header lines are read, and the learner matches the columns to the fields of a note type.
- The rating is optional and is development data. It does not change the level, and the screen says so.
- The translation coach is called "coach feedback" everywhere, not "review".
- A lesson is New, Started or Done. Done is set by a "Finish lesson" button, not guessed from the steps visited, since steps can be skipped. The last step is stored, so that a lesson reopens there.
- Started means played, or another step opened. Being shown on Today is not enough, because a new lesson appears there by itself.
- Typed translations stay in the browser until they are sent to the coach. Then they are stored with the feedback.
- Tadoku books have progress but no rating: the app did not make them.
