# Japanese Daily Digest: design handoff ("A · Paper", desktop)

This file covers only the current design. The screens are 1920 × 1080 desktop screens in light and dark. There are no phone layouts.

The `.dc.html` files are the source of truth for exact copy, spacing and behaviour. They are interactive: switches, tabs, cards, Finish and the source picker all work. Where this file and a file disagree, the file wins.

## Files

There is one component file per screen, with props for its states. The small wrapper files each show one state on the canvas.

| Screen | Component | Props |
|---|---|---|
| Today | `TodayStates.dc.html` | `kind`: empty, another, paste, waiting, unopened, generating, remake, paused, pausedauto, monthly, interrupted, failed, setup |
| Lesson: details, Listen, Read, Translate | `Lesson.dc.html` | `step` (listen, read, translate), `details`, `why`, `whyKnown`, `remake`, `audio` (ready, partial, none, making, failed), `tr` (empty, feedback, failed, done), `trSide`, `side` (gloss, gram), `dup`, `cardError`, plus demo props for card placement (`word`, `grammar`, `particle`, `right`, `bottom`, `bang`) |
| Word card | `WordCard.dc.html` | `state`: above, saved, known, both, nolevel, atlevel, grammar, particle, long, loading, none, longword; `large` |
| Glossary row | `GlossaryRow.dc.html` | `state`: above, saved, known, both, nolevel, dup1, dup2 |
| Error popup | `ErrorToast.dc.html` | `word`, `action` (save, know), `raw` |
| All card states on one sheet | `WordStates.dc.html` | `dark` |
| How it was made | `HowMade.dc.html` | `variant`: sample, nopass, n1, remake, nogram, stopped, working; `view` (pipe, d1, d2, d3, cmp, req); `sel` |
| Library | `Library.dc.html` | `variant` (normal, empty), `paste`, `q` |
| Words & Grammar | `Words.dc.html` | `tab` (saved, known, grammar), `empty`, `removed`, `q` |
| Settings | `Settings.dc.html` | `audioOff` |
| Tadoku | `Tadoku.dc.html` | `step` (listen, read), `finished`, `zoom` (0 to 3) |

Every component also takes `dark`. `tokens.css` holds all colours. Light and dark come from `light-dark()`.

## Global rules

- **Header:** "Japanese Daily Digest" links to Today. The tabs are Today, Library, Words & Grammar and Settings. The theme button reads "Dark theme" or "Light theme".
- **Type:** Literata for the interface and the system Japanese font for Japanese. Read text is 26px with line-height 2.35, and furigana is 0.46em.
- **Sizes:**
  - Buttons are 44px tall with an 8px radius, or 40px in dense places. Fields are 48px tall with a 12px radius.
  - Screens that fill the window have 64px sides.
- **Contrast:** 4.5:1 for text, 3:1 for control borders (`--track`). Dark body text stays under about 10:1.
- **Focus:** every control shows a focus ring.
- **Keys:** Space, Left, Right, - and + belong to the player. Escape closes cards, popovers and panels.
- **Statuses:** a status always has a word, never colour alone. Signs are added: ✓ passed or done, ✗ failed, … working, ■ stopped here, – not checked or skipped.
- **Copy:** plain, with no emoji and no exclamation marks.
- **Errors:** say what happened, what was kept and what to do, then the raw error in monospace.
- **Numbers:** no invented numbers and no percent progress.
- **Levels:** the level is "about N3" with "Why?". Library tables use the short "~N3", with "about N3" as the tooltip.
- **Not used:** no streaks, no badges.
- **Lesson credits:**
  - Text: "Adapted for language learners from 「title」, Wikinews contributors (ウィキニュースの寄稿者), CC BY 4.0. Original article on Wikinews. Voice: VOICEVOX:剣崎雌雄."
  - "Original article on Wikinews" is a short link, not the full address.

## Tokens

The colours are unchanged from the app's `tokens.css`; this update needs no new colours. These are the colours the new parts use:

| Token | Light | Dark | Used for |
|---|---|---|---|
| `--grammar` | #e4d5f0 | #553f66 | grammar phrases when Highlight grammar is on |
| `--shade` | #14120f (45% light, 60% dark) | | behind the Remake and paste panels |
| `--ok` / `--ok-bg` | #2e6b3a / #e2eddd | #9cd3a8 / #2f4634 | the Known toggle when on, Passed, Done, "Meaning correct." |
| `--warn` / `--warn-bg` | #8a4b00 / #f6e7cf | #f0bd80 / #4d3d28 | missing audio, paused, "loose" and "too far" verdicts, the level chip in grammar items |
| `--bad` / `--bad-bg` | #a3321f / #f7ded8 | #f4aa98 / #53332d | failed, "Meaning changed.", the error popup, the delete × |
| `--selected` | #dce4f2 | #3a4765 | the open Why? button, the working step, "changed" in the Remake table |
| `--highlight` | #f0e4c3 | #4c412b | the sentence being played in Read |

New size tokens:

| Token | Value | Used for |
|---|---|---|
| `--side-column` | 30rem (480px) | the glossary and grammar column in Read, and Your translations in Translate |
| `--icon-button` | 2rem (32px) | the Save and Know icon toggles |
| `--toast-width` | 35rem (560px) | the error popup |

The existing tokens `--card-width` (300px) and `--card-width-large` (384px) size the word card.

---

## Today (`TodayStates`)

**Start states** use two columns, max 1552px, centred vertically.
- **Left column:** meta line "Today · Saturday 26 December", H1 38px, a lead sentence, then the Source select. The options are Wikinews, SCP Foundation Japan, Tadoku and Pasted text. Below it: "Level: N3 · change in Settings", then the primary button.
- **Right column:** cards.

The start states:
- **empty**
  - H1 "No lesson for today yet". Lead "Pick a source and make today's lesson. It takes a few minutes." Button "Make today's lesson".
  - Card "What happens next":
    1. "A text is picked from Wikinews, and split into parts if it is long." SCP says "A story is picked from SCP Foundation Japan, …". Tadoku says "A Tadoku book is picked that has not been read yet."
    2. "It is rewritten at about your level. Each draft is checked for facts, level and fidelity to the original, and rewritten if a check fails."
    3. "Translations, furigana and audio are added."
  - Then "This takes a few minutes. You can leave the page; the lesson keeps going."
- **another**
  - H1 "Make another lesson". Lead "Today's lesson stays in your Library. Pick a source for one more."
  - Buttons "Make another lesson" and the link "Back to today's lesson".
- **paste** (Source set to Pasted text)
  - The right card becomes a form with a Title field (placeholder 無題) and a "Japanese text" field.
  - Under it: the character count or "Nothing pasted yet", then "The text is sent to Google Gemini's free tier to make the lesson, which may use it to improve its products."
  - Button "Make a lesson from this text", disabled while empty.
- **waiting**
  - Card "A pasted text is waiting", showing the title (公園のごみ, mock) and "Part 2 of 3" only.
  - "The text was long, so it was split. Part 1 is already a lesson. This makes the next part."
  - Link "Discard the rest of this text". Button "Make a lesson from part 2".
- **unopened** (scheduler; new)
  - H1 "No lesson today". Lead "The last 3 daily lessons were not opened, so no new one was made today."
  - Extra card "Why there is no lesson", with an accent left border: "The app makes one lesson a day by itself. After 3 lessons in a row that were not opened, it stops, so that lessons do not pile up. Open one of them, or make a lesson here, and it starts again tomorrow."
  - Plus the link "Open the Library".

**Being made** uses one column, max 1120px.
- **Layout from the top:**
  - Meta line "Today · Saturday 26 December · Wikinews · N3".
  - H1 "Making the lesson".
  - The Japanese title, 21px.
  - A status box with an accent left border: "Draft 2: checking the level" in bold, then "This takes a few minutes. You can leave this page; the lesson keeps going."
- **11 steps:** Pick article, Topic check, Split, Simplify, Fact check, Level check, Fidelity check, Translate, Furigana, Audio, Save.
  - Each row is a 24px round sign, the name (18px) and a status word on the right: Done, Working… (bold), Waiting, Stopped here, Failed, or Skipped in a remake.
- **Drafts:** they sit under Simplify, indented 38px. Each draft card is "Draft N" with three rows: Facts, Level and Fidelity. Each row has a chip: ✓ Passed, ✗ Failed, … Checking, Waiting, – Not checked, or ■ Stopped here.
- **A failed level check** shows its reason apart:
  - The line "Too many grammar patterns one level above N3: 3 different, at most 2 allowed. Rewrite at least 1 of these."
  - Then one item per pattern, with rows Phrase, Pattern (with an "about N2" chip) and Suggestion. These come from `grammar_that_failed`.
  - The same block is used in How it was made.
- **remake** (new)
  - Meta "Remake of the lesson of 23 December · Wikinews · N2". H1 "Remaking the lesson". Status "Draft 1: simplifying at N2".
  - Note: "When the remake is done, the old lesson moves to Outdated lessons in the Library. If it fails, the old lesson stays as it is. You can leave this page; the remake keeps going."
  - Pick article, Topic check and Split show "Skipped in a remake".

**Stopped states** use two columns.
- **Left column:** meta, H1, Japanese title, then a card with a coloured left border: amber for paused and interrupted, red for failed. The card holds a bold headline, a sentence, details and an action.
- **Below the card:** "Where it stopped" (or "Drafts so far" when failed), the draft cards, and the link "See how far it got", which opens How it was made.
- **Right column:** card "Or make a different one", with the Source picker, "Make a new lesson" and a note: "This lesson stays in the Library under Stopped while being made. You can resume it there later." When failed: "The drafts of this lesson stay in the Library under Stopped while being made."

| kind | H1 | Headline | Text | Details | Action |
|---|---|---|---|---|---|
| paused | The lesson is paused | The daily AI limit was reached. It resets at Sun 27 Dec, 10:00. | Nothing resumes by itself. After that, press Resume to go on. | gemini-3.5-flash-lite: 0 of 500 requests left / gemini-helium: 16 of 20 requests left | Resume, disabled, with "Resume works again after the reset." |
| pausedauto (scheduler on; no frame) | same | same | It goes on by itself after the reset. You can also press Resume then. | same | same |
| monthly (new) | The lesson is paused | The monthly spending limit was reached. | The lesson stopped at draft 2, level check. Raise the limit in Settings, then press Resume to go on at once. | Spent in December: 5.00 EUR of 5.00 EUR | Resume (works at once), plus "Raise the limit in Settings" |
| interrupted | The lesson was interrupted | Making the lesson stopped at draft 2, fidelity check. | The app was closed or restarted. The drafts so far are kept. Resume goes on where it stopped. | | Resume |
| failed | The lesson could not be made | Translate failed: the AI service returned an error three times. | The drafts are kept. Try again starts the lesson from the beginning. If the service is busy, try again later. | 503 UNAVAILABLE: The model is overloaded. Please try again later. | Try again |

"Nothing resumes by itself" is shown only while the scheduler is off.

**Setup** has "First start", H1 "Getting ready", and the text "Some things are still missing. Lessons can be made once the dictionary, the JLPT word list and the AI key are ready. The Wikinews archive is needed only for Wikinews lessons, and the SCP stories only for SCP lessons."
- A list card holds one row per need. Each row has its name, a status chip with sign and word, and an explanation.
- **Dictionary (JMdict)**
  - Downloading: "Downloaded once and kept on this computer. You can leave this page open."
  - Ready: "Downloaded and imported."
- **JLPT word list**
  - Missing: "Level checks need it, and it can't be downloaded for you." Then 3 steps:
    1. "Download the JLPT word list as a CSV file. The README links to it."
    2. "Put it in the app's data folder."
    3. "Press Check again."
  - Button "Check again".
- **AI key**
  - Missing: "Lessons are made with Google Gemini, which needs your own API key." Then 3 steps:
    1. "Create a free API key in Google AI Studio."
    2. "Add it to the app's configuration file. The README shows where."
    3. "Restart the app."
- **Wikinews archive**
  - Downloading: "The Wikinews articles that lessons are picked from, downloaded once and kept on this computer."
  - Download failed: "The download stopped. Nothing was kept. Check the internet connection, then try again." With the raw error "ECONNRESET: connection reset by dumps.wikimedia.org" and the button "Try again".
- **SCP stories**
  - Downloading: "Stories from SCP Foundation Japan, downloaded once and kept on this computer."
  - Ready: "Downloaded and kept on this computer."

## Lesson bar and lesson details (`Lesson`)

**Bar:** 60px tall, 64px sides. From left to right:
- Steps "1. Listen", "2. Read", "3. Translate". The current step has a 3px accent underline.
- The Japanese title, 19px bold, one line with ellipsis and a tooltip.
- "Published 13 August 2008".
- "Show lesson details ▾" (or "Hide lesson details ▴").
- "Make another lesson", as a secondary button.

The bar is the same in every step.

**Details** are closed at first. When open, the title and date leave the bar and a header opens above it.
- **Left side:**
  - "Wikinews, lesson of 23 December 2026".
  - The title, 32px bold.
  - One row with the level chip "about N3", the "Why?" button and the labels. Labels have dashed borders, for example "Lite: made with the cheaper model".
- **Right side:**
  - "Originally published **13 August 2008** (18 years ago)".
  - The actions "How it was made" (secondary) and "Remake lesson" (primary, with a refresh icon). Remake lesson is not offered for Tadoku books.
- **Why? popover:** 470px wide, opens under the Why? button.
  - It starts with "**An estimate, not an official JLPT level.** The target was N3."
  - Then a list:
    - "87% of the words with a JLPT level are at N3 or below."
    - "14 words above N3: 保持 (N1)、逆転 (N1)、タイム、メダル、…、覆う (N2)"
    - "4 words not in the JLPT word list: こぶし、コカ、沈め、競泳"
    - "Known grammar, not counted: 〜た後"
  - **When known words make it fit** (`whyKnown`):
    - The chip reads "about N2".
    - A green box adds: "For most learners this text is about N2, but it fits your N3 lessons, because you know its hardest words."
    - The last list item becomes "Not counted, because you know them: メダル、握手、決勝 (words), 〜た後 (grammar)".
    - This is not the same as the label "Harder than requested".

**Remake lesson panel:** a drawer on the right, 760px wide, over the shade. Escape or a click on the shade closes it.
- **Header:** "Remake lesson", the title on one line, and ×.
- **Intro:** "The same text, made again from the beginning: simplified, checked, translated, with new furigana and audio."
- **Level:** N4, N3, N2, N1, set to the lesson's level. Under it: "This lesson is about N3. At N1 the original text is used as it is."
- **Models:**
  - "The remake uses the models configured now. They are set in the configuration file, not here."
  - A read-only table: Step | This lesson was made with | Configured now. A "changed" chip marks a different model.
- **Good to know:**
  - "It starts from the beginning and uses AI requests from today's limit, or money with the paid profile."
  - "Progress is shown on Today. If the remake fails, this lesson stays as it is."
  - "The remake is saved as a new lesson. This lesson moves to Outdated lessons in the Library and stays there until you delete it."
  - "Your translations, coach feedback and rating stay with this lesson."
- **Footer:** "Cancel" and "Remake at N3". The level updates the button label.

## Listen

The player is a centred card, max 920px.
- **Above the card:** "Listen first. The text is hidden until the Read step."
- **Card contents:**
  - Top row: "Sentence", then a 56px counter "4 / 12". At the top right, "Go to sentence" with a plain number field (no arrows).
  - Segment bar: one segment per sentence, grouped by paragraph, all 14px tall. Played segments are dark, the current one is accent, and those still to come are light. Sentences without audio are striped amber gaps. Under it, a slider.
  - Bottom row: Speed (0.75×, 1×, 1.25×), Previous, Play (80px), Next, and Play mode (Play all, One sentence).
  - Footer: "VOICEVOX:剣崎雌雄" and "Space: play or pause. Left and Right: change sentence. - and +: speed."
- **Under the card:** "Next: Read", then the credits.

The states:
- **partial:** an amber note inside the card: "**Sentences 6 and 9 have no audio.** The player skips them. They are the striped gaps in the bar." Button "Make the missing audio".
- **none:** a card "No audio for this lesson": "The voice service was off when this lesson was made, so there is nothing to listen to yet. You can make the audio now, or go straight to Read." Buttons "Make audio" and "Go to Read".
- **making:** a card "Making audio": "You can go to Read meanwhile. The player appears here when the audio is ready." Button "Go to Read".
- **failed:** a card with a red left border, "The voice service is not answering": "No audio was made. The lesson text is kept. Start the voice service, then try again, or go on with Read." Raw error "connect ECONNREFUSED 127.0.0.1:50021". Buttons "Try again" and "Go to Read".
- **Read without audio:** no player bar, and no sentence is highlighted.

## Read

- **Toolbar:** four switches: Furigana (on), Original text beside it (off), Highlight grammar (on), and "Glossary and grammar" (off). The last one opens the 480px side column.
- **No original:** the Original switch is disabled, with "The original text isn't available for this lesson."
- **Text:**
  - The text uses the full width with 64px sides, at 26px / 2.35 and the current colours.
  - Words have no underlines. Only the word being pointed at is highlighted.
  - Line breaks fall only between words: each word and its punctuation stay together.
- **Original text beside it:** two columns, with the sticky headings "Adapted, about N3" and "Original, Wikinews".
- **Highlight grammar** marks grammar phrases with `--grammar`.
- **The sentence being played** gets `--highlight`.
- **"!" after a sentence:** it opens a card "**Voice and furigana may differ**", saying "In sentence N, the voice may read a word differently from the furigana."
- **Player bar** at the bottom, in every step except Listen.
- **Credits** at the end of the text.

**Word card:** 300px wide, or 384px when it holds a lot.
- **Opening:** it opens on hover and focus, pins on click or Enter, and Escape or × closes it.
- **Placement:** it opens below the word. For a word in the right half, it is right-aligned to the word. For a word near the player, it opens above.
- **Line 1:** the word, 28px bold (22px when longer than 6 characters), and × when pinned.
- **Line 2:** the reading (accent) · part of speech (muted).
- **Meaning:** under line 2 when the card also shows a level or a grammar link.
- **Footer row:**
  - Left: "JLPT: about N1" (or "not in the word list"), and "Grammar: 〜と合わせて" as a link to the note.
  - Right: two 32px icon toggles. The bookmark is "Save word" / "Saved" and turns accent when on. The check is "I know this" / "Known" and turns green when on.
- **When I know this is offered:** only above the level, or without a level. Never for particles or names. For a word at or below the level, only Save is shown.
- **Particle card:** only the word, reading, meaning and grammar link.
- **Loading:** "Looking up the meaning…".
- **No meaning:** "No meaning found in the dictionary."
- **Two readings of one word:** 金 (きん, gold, sentence 4) and 金 (かね, money, sentence 10) are two glossary entries. The card shows the reading that was clicked.

**Glossary row:** 432px.
- Line 1: the word (21px), the reading and an "in sentence N" chip.
- Line 2: the meaning and "(about N2)".
- Right side: the same two icon toggles.

**Side column:** "Glossary" and "Grammar" tabs, each with a count. Grammar notes have:
- the pattern, the phrase, the level and the clause
- the explanation
- up to 2 examples, with "The examples are written by a model."
- a small "I know this" button, which turns green and reads "Known".

There is no gloss.

**Error popup:** 560px, sticky at the bottom right of the text, above the player.
- Red background tint, a 1.5px red border and a round "!".
- Title: "Couldn't mark 逆転 as known." or "Couldn't save 保持."
- Then "Nothing was changed. Try again, or wait a moment and try later.", the raw error (mock: SQLITE_BUSY), "Try again" and ×.

## Translate

- **Toolbar:** "Furigana" (off at first) and "Your translations" (opens the side column; closed at first). Then the hint "Write your own English. Translate as many sentences as you like. None are required."
- **Rows:** a 40px number column, then the sentence (23px / 2.2) and a textarea ("Your translation"). Under the textarea, "Reveal reference". The reference box reads "Reference", the English sentence and "Hide".
- **Coach verdicts:** a box with a 4px left border, the verdict in bold and a comment.
  - "✓ Meaning correct." (green)
  - "~ Meaning correct, but loose." (amber)
  - "≠ Too far from the sentence." (amber)
  - "! Meaning changed." (red)
- **Side column** (480px):
  - Heading "Your translations" with ×.
  - "N of 12 sentences translated".
  - "Get feedback" (primary). It reads "All translations have feedback" and is disabled when there is nothing new.
  - "Reveal all references" and "Hide all references".
  - "The coach comments on meaning, not wording. Feedback does not reveal the references."
  - Privacy note: "When you ask for feedback, your translations are sent to the AI provider in your configuration, by default Google Gemini. On its free tier Google may use them to improve its products."
  - At the bottom: "Done with this lesson?", "Finishing marks it Done in your Library. You can still come back to it." and "Finish lesson".
- **Coach failed:** "**The coach could not give feedback.** It did not answer. Your translations are kept. Try again in a moment." Raw error "429 RESOURCE_EXHAUSTED: Quota exceeded". Button "Try again".
- **Finished:**
  - "✓ Lesson finished. It is marked Done in your Library. You translated 4 of 12 sentences."
  - "How hard was it? Optional", with "This is development data for checking lessons. It changes neither later lessons nor your level."
  - Radios: Too easy, Right, Too hard. After a choice: "Saved. You can change it, but not clear it."
  - Then "Back to the Library".

## How it was made (`HowMade`)

The page fits one screen.
- **Header:** "Back to the lesson", "Wikinews · started Wed 23 Dec, 21:09", the H1 "How it was made", a result chip and stats.
  - The stats are drafts, requests and "332.9 s in requests".
  - There is no total time and no draft score.
  - Also in the header: the label "Lite: made with the cheaper model" and "Trace in Langfuse".
- **Tabs:** Pipeline, Draft N (with its verdict), "Original and final" (at N1: "Original text") and "Requests and tokens".

**Pipeline tab**
- **Graph:** 450px tall. "Simplify and check" is a soft-filled loop area.
- **Nodes:** 196 or 214 × 80px. Each shows the step, a sign and word, and the model name only.
- **Node colours:**
  - Done or passed: ok.
  - Failed: bad.
  - Working: selected.
  - Stopped here: bad with ■.
  - Not reached or skipped: dashed.
  - The selected node gets a ring.
- **Draft rows:** labelled "Used for the lesson" or not used. A return arrow reads "Level check failed: back to Simplify with N grammar problems".
- **Empty rows:** "Draft 3 not needed: …", "only if draft N fails a check." or "not reached."
- **Under the graph:** "Solid line: the path this lesson took. Dashed: a path it did not take. Select a step to see it below, or a draft to open it. Tab and Enter work too."
- **Step details:** a 4-column list with "Open draft N for all checks and its text" and "Original article on Wikinews".
- **What each step uses:**
  - Pick article, Topic check, Simplify, Fidelity check and Translate: the model.
  - Split, Fact check, Furigana and Save: "code".
  - Level check: "code and word list, gemini-helium".
  - Audio: "VOICEVOX".

**Draft tab**
- **Header:** verdict chips Facts, Level and Fidelity.
- **Left column (760px):** the Level card, with the grammar items (Phrase, Pattern, Suggestion), word chips and warnings.
- **Right column:** the Fidelity card, shown only when there are issues, and the draft text.
  - Wavy underlines mark long sentences. "Fixed in draft N" notes what the next draft changed.
  - Fidelity issue copy, major: "Not faithful to the source, <kind>: "<draft>" (source: "<original>"). <why>".
  - Fidelity issue copy, minor: "Minor difference from the source, <kind>: …".
  - A passed check shows "Passed". An unchecked one shows "Not checked".

**Other tabs**
- **Original and final:** two columns with no highlights, and "Changes are not marked: nearly every sentence changes."
- **Requests and tokens:** a table with Model, Steps, Requests, Seconds in requests and Tokens. Note: "Steps that use code or VOICEVOX make no model requests."

**Variants**
- nopass: "Harder than requested: no draft passed every check".
- n1: "Lesson made from the original text".
- remake: the first three steps read "Skipped in a remake", with the note "A remade lesson starts from the same text, so this step does not run again."
- nogram: a single draft with "Grammar was not checked.", in a neutral style. The run start says the same when the check is turned off.
- stopped: an error banner, the raw "503 Service Unavailable: The model is overloaded." and "Stopped: no lesson made".
- working: "No final text yet: the lesson is still being made."

## Library (`Library`)

- **Header:** "Library", "N lessons" and "Paste text".
- **Filters:** Search titles, Source (All sources, Wikinews, SCP Foundation Japan, Tadoku, Pasted text), Level and Status. Under them, "Newest first", or "N of M lessons" when filtered.
- **Sections:** collapsible, in this order: Done, Unfinished, Outdated lessons, Stopped while being made. A section shows only when it has rows.
- **Lesson tables:** fixed layout. Columns: Date 120, Title (one line with ellipsis and a tooltip, then its labels), Originally published 170, Source 210, Level 70 ("~N3"), Status 120, then a 44px column with the red × (32px, aria "Delete <title>").
  - Delete is not designed further yet: the × only stands for it.
- **Outdated lessons:**
  - Note: "A remake replaced these lessons. They keep your translations, coach feedback and rating, and stay until you delete them."
  - Columns: Date, Title, Replaced by ("The remake of 26 Dec 2026"), Source, Level, Status, ×.
- **Stopped while being made:**
  - Note: "Resume goes on where the lesson stopped. Try again starts it from the beginning."
  - Columns: Date, Title, What happened 360, Source, Level, Status, then Resume or Try again and ×.
  - Remakes carry the label "Remake".
- **Labels:** "Audio incomplete" and "No audio" (amber), "Lite: made with the cheaper model" (dashed), "Remake" (soft).
- **Statuses:** New, Started, Done, Paused, Interrupted, Failed.
- **Empty and no match:** an empty Library shows a ghost table. No match shows "No lessons match", "Nothing matches “q”. Try fewer words, or other filters." and "Clear search and filters", plus the hint "Search looks at titles only".
- **Paste panel:** a 960px drawer. "Paste your own text" and "It becomes a private lesson, kept in your Library only." Fields Title and Japanese text, the stats, the Gemini free-tier note, "Cancel" and "Make lesson".

## Words & Grammar (`Words`)

- **Tabs:** Saved words, Known words, Known grammar.
- **Count lines:**
  - "N saved words", with "Export CSV for Anki".
  - "N known words. Later lessons don't count them as hard."
  - "N known patterns. New lessons do not explain them."
- **Search:** not on the grammar tab. Hint: "Search looks at the word, its reading and its meaning."
- **Rows:** one line each. Word, Reading, Meaning, From lesson (560px, ellipsis and tooltip), the date and "Remove". After removing: "Removed X. Undo".
- **Empty tabs:**
  - "No saved words yet". "While you read, press Save word on a word card or in the glossary. Saved words can be exported for Anki."
  - "No known words yet". "While you read, press I know this on a word above your level. Later lessons then don't count it as hard."
  - "No known grammar yet". "While you read, press I know this in a grammar note. New lessons then don't explain it."
- **No match:** "Nothing matches “q”" and "Clear search".

## Settings (`Settings`)

This is a 1920 × 1080 screen that scrolls.
- **Title row:** "Settings" and "Changes apply to lessons and audio made from now on."
- **Two columns of cards, with 24px gaps.** The two columns end at almost the same height.
  - Left column: Level, Voice, Leave out these topics.
  - Right column: AI spending this month, AI requests today.
- **Under the columns, full width:** Weekly rotation, then Sources and credits.

The cards:
- **Level:** "Lessons are rewritten at about this level." Radios N4, N3, N2, N1.
- **Voice:**
  - The select shows 剣崎雌雄 (ノーマル), with "Used for new audio. The player names the voice of each lesson." and "Credit: VOICEVOX:剣崎雌雄."
  - **Voice service off:** the select is disabled, with an amber note: "**The voice service is not answering**, so the list of voices could not be loaded. Your chosen voice is kept. New lessons are made without audio until it runs. Start VOICEVOX, then press Check again." Raw "connect ECONNREFUSED 127.0.0.1:50021". Button "Check again".
- **Leave out these topics:** "An AI model reads each text before it becomes a lesson, also texts you paste. It can miss some. Tadoku books are not checked." Checkboxes Sexual content and Graphic self-harm.
- **AI spending this month:**
  - "Counted by this app at list prices for the main profile. The lite profile is taken to run on Google's free tier and adds nothing. It starts again at Fri 1 Jan, 10:00."
  - "€0.00 spent" and "**€5.00 of €5.00 left**", with a bar.
  - "Monthly limit in EUR": a field and "Save limit", the same height. Save limit is disabled until the value changes.
  - "A request that could go over the limit is not sent, and the lesson is paused. So a small part of the limit can stay unused."
- **AI requests today:** "The daily limits reset at Sun 27 Dec, 10:00. Lite profile: every step uses the cheaper model, except the grammar check while its model has enough requests left." Then one row per model: name (roles) and "N of M requests left", with a bar under it.
- **Weekly rotation:** a "Not available yet" chip and "A source for each day of the week. For now, choose the source on the Today screen when you make a lesson." It stays a placeholder: the scheduler is set in the configuration file.
- **Sources and credits:** 3 × 2 grid: Articles, Stories, Books, Dictionary, Word levels, Voices. Links have short text. There is no AI models card.

## Tadoku (`Tadoku`)

Tadoku books have Listen and Read only. They keep their design apart from these points:
- **Header:** "Today's lesson · Tadoku · made 20 December", the title, and "Tadoku Level 2 · the publisher's own scale".
- **Read:**
  - Two PDF pages at a time.
  - Zoom row on the left: −, the percentage (100, 125, 150, 200%), + and "Fit to window". The pages scroll when zoomed.
  - Page row in the centre: "Previous", "Pages [2-3] of 14", "Next".
  - On the right: "Finish book".
- **Credits** under the pages: "「title」, NPO多言語多読, CC BY-NC-ND 4.0, shown unmodified: no furigana, word lookup or translation. Book on tadoku.org. Narration: NPO多言語多読."
- **Narration player** at the bottom (−10, Play, +10, time, slider, speed).
- **Not here:** no furigana, word lookup, translation or rating.

---

## Mock data

These values stand in for real data and shouldn't be taken as real.
- **How it was made:**
  - Tokens per request (5400, 900, 8200, 6300, 8100, 6200, 7600, 4900; 47,600 in all). Gemini model names are placeholders.
  - "332.9 s in requests", taken from the sample.
  - The three-draft "nopass" variant, with the fidelity issue explanation and its quotes.
  - The stopped run's error.
- **Library and Words & Grammar:**
  - Library statuses, labels, dates, the "What happened" texts and the remake and outdated rows.
  - The paste example text.
  - Words & Grammar rows: the first 9 glossary words. Known words メダル and 握手; known grammar 〜た後, 〜ので, 〜より.
- **Read:**
  - The meaning of と, "[meaning from JMdict]" for words without one, the parts of speech, and the long-word example 北京国家水泳センター.
  - The 金 duplicate entries.
  - The SQLITE_BUSY error.
- **Remake panel:** the configured models (gemini-3.8-flash for Simplify and Translate).
- **Listen and Translate:**
  - Which sentences have no audio (6 and 9).
  - The four sample translations and coach comments.
  - The ECONNREFUSED and 429 errors.
- **Today:**
  - The date, the reset times and the requests left.
  - The spending figures (5.00 EUR), the pasted text 公園のごみ (part 2 of 3), and the 503 and ECONNRESET errors.
- **Settings:** the spending and request figures.
- **Tadoku:** the title "[本のタイトル]", the page images, the narration length and "[Tadoku book title]" in the Library.

## Still open

- **Delete lessons:** only the small red × exists. Restore, the "Deleted" list and the rule that a lesson being remade can't be deleted are not designed yet.
- **Remake dates:** the remake is a new lesson, and the old one moves to Outdated lessons. Which date the new lesson shows (the new date, or the old lesson's date) is not decided. The design shows the new date (26 Dec).
- **Scheduler:** that opening one of the unopened lessons, or making one, starts the daily lessons again is an assumption. So is the wording of the "scheduler on" paused text.
- **Tadoku book title:** needed.
- **"~N3":** whether "~N3" should replace "about N3" outside the Library tables.
- **Links:** the scp-wiki-jp dataset and "JLPT vocabulary by level" in Settings have no address yet.
- **Room left for later:** Dictation as a 4th step, an English title, more sources, correcting furigana and phone layouts.

## What changed in this update

- **How it was made:** a pipeline graph with a loop and draft rows, all step states and tabbed views. Failed-draft reasons are shown apart (phrase, pattern, level, suggestion). There are variants for no passing draft, N1, remake, grammar not checked, stopped and still working.
- **Read:**
  - "Highlight grammar" replaces "Grammar". "Glossary and grammar" is a switch.
  - Words have no underlines, line breaks fall only between words, and the "!" card explains voice and furigana.
  - The word card has part of speech, icon toggles for Save and I know this (green when Known) and a grammar link. Known words are separate from saved ones.
  - The particle card is trimmed. Two readings of one word get two glossary entries. A failed word action shows an error popup.
- **Lesson details:**
  - Information and actions are apart. Why? explains known words.
  - New "Remake lesson" panel. A remake makes a new lesson, and the old one moves to Outdated lessons.
- **Listen:** the bar no longer raises anything, "Go to sentence" has no arrows, and all brief states are designed.
- **Translate:** its own Furigana switch, a side column closed at first, 4 coach verdicts, and a rating that can't be cleared.
- **Today:**
  - 11 steps, 3 checks per draft, structured failure reasons and a monthly spending pause.
  - The scheduler states, a remake being made, and setup with the Wikinews archive and SCP stories.
- **Library:** one view with Done, Unfinished, Outdated lessons and Stopped while being made (remakes marked). The tables are compact ("~N3", one-line titles) and have a small delete ×.
- **Words & Grammar:** tabs for Saved words, Known words and Known grammar, with one line per row.
- **Settings:** balanced columns and the AI spending card in EUR. The AI models card and the voice-terms sentence are gone, and the limit row is aligned.
- **Tadoku:** zoom, "Pages 2-3 of 14", and credits under the pages.
- **Credits:** the address is now a short link.
- **Tokens:** three new size tokens (`--side-column`, `--icon-button`, `--toast-width`). No colour changes.
