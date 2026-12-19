# Japanese Daily Digest: design handoff

> This handoff does not match the app everywhere. "Corrections" below and SPEC.md win. The phone layouts are not being built for now.

## Corrections

Data and wording:
- Credits: show `attribution` from the API, never a fixed text. The voice credit follows the chosen voice.
- Today needs a state for "no lesson yet", with a "Make today's lesson" button, and a way to make another one. Lessons are started by hand, so do not promise that a new one arrives tomorrow.
- Paused: nothing continues by itself while the scheduler is off. Show a Resume button, enabled after `resets_at` from the API. An `interrupted` run needs Resume too.
- Failed: this also covers outages and other errors, not only drafts with wrong facts. Show `error`.
- Every draft gets both the fact check and the level check, so progress rows need room for two verdicts.
- Missing states: no LLM key, VOICEVOX still down after "Generate audio", a failed coach request, empty Library and Words, and the `length_off_target` label.
- First start also downloads the Wikinews dump and the SCP dataset. The word list never downloads by itself, so it is "Missing", not "Waiting". Its path is `data/jlpt/jlpt_vocab.csv` and the link is `word_list_url`.
- The words CSV has three columns (word, reading, meaning) and no source sentence.
- Original text is offered from N3 up only.
- The lesson title is the original Japanese one. There is no English title yet.
- Weekly rotation is not built.
- The topics to leave out apply to every source except Tadoku, not only to horror stories.
- Not available from the backend: times for steps without an LLM call, download percentages, progress while audio is made, and "Play a sample".

Layout and interaction:
- Word card: in a real lesson it would open off screen, below the whole text. Use a small card over the word instead. Hovering shows it, and a click or Enter keeps it open so that "Save word" can be reached. Escape closes it.
- Dotted underline: use `text-decoration` with an offset. A border sits nearer the next line's furigana than its own word.
- Translate: allow feedback on any sentences the learner has filled in, without revealing every reference first, and always show Next. The button is "Reveal all references", not "Submit and reveal all": nothing is submitted.
- There is no "Rate" step: "Finish lesson" and the rating are at the end of Translate (D39).
- Dark theme: softer than in the prototypes and screenshots, which have a near-black background. The token table below has the current values (D39).
- Switch knob: use `onAccent`. White on the dark accent has a contrast of 1.8:1.
- Serve Literata from the app, not from Google Fonts, so that it works offline and makes no outside requests. Do not load Noto Sans JP: Japanese uses the system's fonts (D39).

## Design

Design direction: **A · Paper**, a calm e-reader. This folder holds the clickable prototype sources (`*.dc.html`) and this spec. Build the real UI from this spec. Read the `.dc.html` files for exact markup, copy and states. Their `<script>` blocks hold the mock data and the interaction logic.

Canvas (owner only, needs a claude.ai sign-in): https://claude.ai/artifact/5R2NiKEpiEZXwNKKR5nSNM

## Ground rules

- One local user. No accounts, login, social features or gamification (no streaks, points or badges).
- Japanese text is the main content: large and comfortable, with room above every line for furigana.
- English UI text is plain and short.
- Light and dark themes. Text contrast meets WCAG AA. Every control has a visible focus ring.
- Layouts are fluid. Check them at 360 px (phone) and 1280 px (desktop). On phone, the main navigation moves to a sticky bottom bar.

## Tokens

| Token | Light | Dark | Use |
|---|---|---|---|
| bg | #F7F4EC | #302C27 | page |
| card | #FFFDF7 | #3A3530 | cards, player dock, phone nav |
| text | #1F1D1A | #DED6C8 | body |
| muted | #5E5A52 | #C0B8AA | secondary text, furigana |
| rule | #DDD6C6 | #514A42 | dividers, borders |
| accent | #2F4A7A | #AFC4EC | primary buttons, links, current item |
| onAccent | #FFFFFF | #26231F | text on accent |
| hl | #F0E4C3 | #4C412B | sentence currently playing; changed parts |
| selBg | #DCE4F2 | #3A4765 | selected word |
| track | #8C8577 | #9A9284 | switch track off, input borders (≥3:1) |
| warn / warnBg | #8A4B00 / #F6E7CF | #F0BD80 / #4D3D28 | "check reading", "harder than requested", "Partly done" |
| ok / okBg | #2E6B3A / #E2EDDD | #9CD3A8 / #2F4634 | "Meaning correct", "Finished" |
| bad / badBg | #A3321F / #F7DED8 | #F4AA98 / #53332D | "Meaning changed", failed checks |
| soft | #EFEADD | #403A34 | reference translation, quiet chips |

Type:
- Latin UI: **Literata** (Google Fonts, opsz 7..72, weights 400/600/700), falling back to Georgia, serif.
- Japanese stack: `"Hiragino Sans", "Noto Sans JP", "Yu Gothic", "Meiryo", sans-serif` (load Noto Sans JP 400/500/700).
- Sizes:
  - Japanese reading text: 26 px on desktop and 22 px on phone. Line height 2.35 on desktop and 2.3 on phone, which leaves room for furigana.
  - Furigana `<rt>`: 0.46 em in the muted colour.
  - H1: 34 px on desktop and 26 px on phone. H2: 20 px. Body: 16 px. Meta lines: 13–14 px.
- Toggling furigana switches `rt` visibility between hidden and visible rather than removing the element, so the lines don't jump.

Spacing and shape:
- Reading column: max 760 px. Library, Words and How it was made: max 1040–1120 px.
- Corner radius: 6–8 px on controls, 10–14 px on cards, 999 px on pills.
- Touch targets are at least 44 px.

## Screens and their files

| Screen | Component file | Canvas artboards (wrappers set props) |
|---|---|---|
| Today, all four steps | `Main.dc.html` (props: `step`, `flags`, `noAudio`, `total`, `long`, `demo`, `phone`) | `Today*.dc.html` |
| Today: generating / paused / failed / first start / word list missing | `Status.dc.html` (prop `kind`) | `State*.dc.html` |
| Tadoku lesson | `Tadoku.dc.html` (prop `step`) | `Tadoku*.dc.html` |
| Library (with Paste text) | `Library.dc.html` (prop `paste`) | `Library*.dc.html` |
| Words | `Words.dc.html` | `WordsPhone.dc.html` |
| Settings | `Settings.dc.html` | `SettingsPhone.dc.html` |
| How it was made | `HowMade.dc.html` (prop `tab`) | `HowMadePhone.dc.html` |

`Index.dc.html` and `Lamp.dc.html` are the directions that weren't picked. Ignore them.

## Today

**Header:**
- A meta line ("Today's lesson · Wikinews · Part 1 of 2").
- The Japanese title, then the English title in italics.
- The **original publication date in an outlined box**, with how many years ago it was ("12 March 2011 · 15 years ago"). It's shown prominently so old news doesn't read as current.
- An "about N3" chip and a **why?** toggle, which reveals: "An estimate, not an official JLPT level. 92% of words are at N3 or below; 4 words are above."
- A "How it was made" link.
- Optional labels: "Part 1 of 2", "Harder than requested" (warn colour), and "dev" (dashed chip) followed by the words "made with the cheaper development model".

**Steps:** a tab row reading 1 Listen · 2 Read · 3 Translate · 4 Rate · optional. The learner can move freely between steps, and each step ends with a "Next: …" button.

- **Listen:** the text is hidden. A large player card shows:
  - "Sentence 37 / 124"
  - a **position slider** (`input type=range`, 1…N, with `aria-valuetext` "Sentence 37 of 124")
  - a **Go to sentence** number field
  - prev / play-pause / next
  - speed 0.75× / 1× / 1.25×
  - Play all / One sentence
  - the voice credit "VOICEVOX:剣崎雌雄"

  This scales to lessons of 100+ sentences. Don't render one button per sentence.
- **Read:**
  - The Furigana and Original text switches (`role=switch`).
  - The text runs as one paragraph. The sentence that's playing has the `hl` background; when a lesson is long, scroll it into view.
  - Words that can be looked up have a dotted accent underline. Tapping one opens a word card with the word, reading, meaning, "JLPT: about N3 (approximate)", **Save word** (toggles to Saved) and close.
  - A sentence whose audio reading may be wrong gets a "check reading" tag.
  - Original text appears in a section below, in smaller muted type.
  - **Glossary:** "Glossary · 18 words". It's a compact two-column list on desktop and one column on phone, one line per word. It shows the first 8, then "Show all 18 words". A **Filter** field (word, reading or meaning) appears when there are more than 8. Clicking a row selects that word.
  - **Grammar:** "Grammar · 7 notes". It's an accordion: each row shows the pattern and a one-line gloss, and expands to an explanation plus the sentences that use it. It shows the first 4, then "Show all 7 notes".
- **Translate:**
  - For each sentence: the Japanese (with furigana, no lookup), a "Your translation" textarea and "Reveal reference".
  - "Submit and reveal all" reveals every reference. Then **Get feedback** appears, shows "Getting feedback…", and adds one comment per sentence: "**Meaning correct.** Different wording is fine." (ok) or "**Meaning changed.** This changes the meaning: 担当者 is the person in charge, not the reporter." (bad).
  - The privacy note sits beside the boxes (above them on phone): "Text you type here is sent to Google Gemini's free tier, which may use it to improve its products."
- **Rate (optional):**
  - A "Today's lesson is done" card always shows, so skipping the rating looks finished.
  - "How hard was it? Optional" with a Too easy / Right / Too hard radiogroup.
  - The note: "This is development data for checking lesson quality. It does not change future lessons or your level."

**Player dock:**
- Sticky at the bottom during Read and Translate: prev / play / next, "Sentence 37 / 124", a position slider, the voice credit, speed and mode.
- It's a focusable region. **Space** toggles play (except when a button, input or textarea has focus) and **← →** change sentence.
- On phone, the dock sits above the bottom nav.

**No audio:** the dock becomes "No audio: the audio service was off." with a **Generate audio** button. The button shows "Making audio…", then the normal player. The Listen step shows the same message as a card.

**Footer attribution:** "Adapted for language learners from 「東京都、公園のごみ分別ルールを変更」, Japanese Wikinews, CC BY 4.0. Originally published 12 March 2011."

## Today: other states (`Status.dc.html`)

- **Generating:** a vertical timeline of the 9 steps (pick article, split, simplify, fact check, level check, fidelity check, translate, furigana, audio).
  - Each step is done, active or pending; done steps show their time.
  - The live line (`role=status`) holds the latest event, for example "Draft 2: “2万” is not in the source, simplifying again."
  - **Loops:** the Simplify row holds the draft history (Draft 1: level check failed…, Draft 2: fact check failed…), and its status reads "Draft 3 of 3 max". When a draft fails, the later steps go back to pending.
  - When it finishes, a card reads "Today's lesson is ready" with **Open the lesson**.
- **Paused:** "Today's lesson will continue at 09:00 (when the daily limit resets)."
  - Step chips show where it stopped ("Paused at Level check").
  - Budget meters for both models, with a link to Settings and to Library.
- **Failed:** "No lesson from this article" and "No draft kept the facts right. Try another one."
  - **Try another article** and "See what went wrong" (links to How it was made).
  - The three draft failures are listed.
- **First start (setup):** an overall progress bar, plus rows for the JMdict download, the word import (count) and the JLPT word list (waiting). Use native `<progress>`.
- **Word list missing:** three numbered manual steps. The CSV path `data/jlpt_words.csv` is a placeholder, so use the real one. **Check again** shows an error line if the file is still missing.

## Tadoku

Graded readers are shown unmodified:
- Only Listen and Read.
- A level chip with the publisher's scale: "Tadoku Level 2 · publisher's own scale".
- PDF page viewer with ← Page 3 of 12 →. The page image is a placeholder.
- Narration player with −10 s, play, +10 s, a time scrubber and speed.
- No furigana toggle, lookup, translation or highlighting.
- Credit: "NPO多言語多読, CC BY-NC-ND 4.0. Shown unmodified."
- The book title is a placeholder.

## Library

- Title, then **Paste text**, which opens an inline form: Title, Japanese text, the Gemini privacy note, then Make lesson / Cancel.
- Source and Level filters (`<select>`) with a live count.
- Desktop table: Date · Title (plus "Originally published …" for news) · Source · Level · Status chip (New, Started or Done, from M6). On phone, each row becomes a stacked list item.
- Titles open the lesson at the last step. Failed runs are not listed; Today shows them.

## Words

- A table: Word (row header) · Reading · Meaning · From lesson · Saved · Remove. On phone, each word becomes a card.
- Removing a word shows "Removed 発表. Undo".
- **Export CSV for Anki** (one row per word: word, reading, meaning, source sentence).
- There's no review or flashcard feature, and the screen says so.

## Settings

The page autosaves. Sections:
- Level: an N4–N1 radiogroup.
- Weekly rotation: a select per day. The default is Mon/Wed/Fri Wikinews, Tue/Thu/Sat SCP Tale, Sun Tadoku.
- Voice: a select plus "Play a sample".
- Leave out of horror stories: checkboxes for sexual content and graphic self-harm.
- AI budget today: Gemini 3.8 Flash 16 of 20, Gemini 3.5 Flash-Lite 488 of 500, resets at 09:00.
- Sources and credits:
  - JMdict: EDRDG, CC BY-SA 4.0
  - VOICEVOX: voice 剣崎雌雄
  - Wikinews: CC BY 4.0
  - SCP Foundation: CC BY-SA 3.0
  - Tadoku: NPO多言語多読, CC BY-NC-ND 4.0

## How it was made

This screen is for a portfolio, so it has to make sense to someone who has never seen the pipeline. In order:

1. A one-paragraph summary.
2. Stats: total time, drafts, "5 of 20 main-model requests", and a **View trace in Langfuse** link. The link target is a placeholder (`#langfuse-trace`).
3. The pipeline: 9 cards in a row (2 columns on phone), each with its result and time. The loop steps have an accent border, and a dashed "↺ Loop, 3 drafts" bracket sits under Simplify through Fidelity.
4. Drafts in tabs (`role=tablist`), each with a verdict line in its colour. Problem words get a wavy underline. Each tab has a "What was wrong" card and a list of the problems the next draft no longer has. A draft can fail the fact check and the level check at once.
5. Original and final text side by side, without highlights.
6. A table of models and requests per step, with a total row. Filled from `llm_calls`. The main model does Simplify, Fidelity check and Translate. Flash-Lite picks the article and checks grammar in Level check. Split, Fact check, the word part of Level check, Furigana and Audio use no LLM.

## Mock or placeholder content to replace

- The unsimplified "original" Wikinews text
- Other lessons' titles in Library and Words
- Tadoku book title and pages
- The failed article and its errors
- Requests and timings
- Langfuse URL
- JLPT CSV path and the README link
