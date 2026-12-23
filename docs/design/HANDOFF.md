# Japanese Daily Digest: design handoff, v2 (desktop, 1920 × 1080)

This replaces the v1 handoff. Direction: **A · Paper**. The target is a 1920 × 1080 desktop screen. Phone layouts are out of scope for now.

The folder `prototype/` holds the clickable prototype sources (`*.dc.html`). Each one is HTML markup plus a `<script>` block that holds the mock data and interaction logic. Build the real UI from this spec. Open a prototype file when you need exact copy, states or behaviour.

Canvas (owner only, needs a claude.ai sign-in): https://claude.ai/artifact/5R2NiKEpiEZXwNKKR5nSNM

## Corrections

Where this design does not match the app. They win over the rest of this file (D40).

Facts and data:
- Credits come from `attribution` in the API, never a fixed text. Wikinews is CC BY 4.0, not 2.5. SCP is shown as "SCP Foundation Japan", some of it CC BY-SA 4.0.
- Lessons that stopped while they were made are missing from the Library here. The app lists them below "Unfinished" as "Stopped while being made", with Resume. "Unfinished" means lessons that are new or started.
- The Library shows the JLPT level that Tadoku gives for a book ("about N4"), not "Tadoku Level 2". Level 0 has none, so it keeps its own name.
- The Read step of a book scrolls: the pages and controls fill the window, and the credits are below them. The page list says "Pages 2-3 of 14". It can zoom. Zoomed pages scroll, and while they have the focus and are wider than the window, Left and Right scroll them.
- "No audio" and "Audio incomplete" are labels in the Library too.
- "Check reading" is missing here. A sentence whose audio may differ from the furigana has a small "!" after it, with the explanation in a card on hover, focus or click.
- A paste is "about N sentences": the app splits the text itself. The API gives a waiting text's title and part only, not its length, first lines or date.
- Grammar notes have the phrase, its clause in the lesson, an explanation and up to two examples, but no short gloss. The tab says that the examples are written by a model.
- An open grammar note has "I know this". The Words page is called "Words & Grammar" and has a second tab, "Known grammar", with the same table and undo as the words.
- The adapted text can have fewer or more paragraphs than the original (6 of 14 lessons on 2026-12-20). They are side by side only if the number is the same. The original is not called "unchanged": the app takes it out of the page and may mark readings in it.
- The steps of a run are those in `runSteps.ts`, which has more than the six here.
- Setup also needs the Wikinews archive and the SCP stories. The word list never downloads by itself: its path is `data/jlpt/jlpt_vocab.csv`, and there is no link, because the list is not published.
- A rating cannot be cleared: the API only stores one.
- "Hide lesson details" beside the steps leaves only the title, the steps and "Make another lesson", which is there in every step and not among the details (owner, 2026-12-23). Each lesson starts with its details hidden (owner, 2026-12-20). The publication date stays beside the title, so that its age is seen.
- Furigana in Translate has its own switch, off at first. The side columns of Read and Translate are hidden at first, and a switch shows them.
- In Translate, the count, feedback and references stay in the side column after the lesson is finished. Only the finish part at its end changes.
- The "AI models" card is not part of the app.
- How it was made: Simplify and its three checks are separate steps, as on Today, and each draft has three verdicts (facts, level, fidelity). The changed parts are not highlighted in "Original and final". The main model's daily limit is not shown, because it is not stored with a run.

Behaviour:
- "Japanese Daily Digest" in the header is a link to Today.
- The player's keys work anywhere on the page, except where the learner types (`usePlayerKeys`).
- Level and rating are real radio inputs that look like buttons, not `aria-pressed`.
- The dotted underline is `text-decoration` with an offset. A border sits nearer the next line's furigana.
- Literata is served by the app, and Japanese uses the system's fonts (D39).

Answers to the open questions at the end:
1. Only the word that was pointed at is highlighted.
2. Lessons made since 2026-12-23 do, see grammar notes above.
3. In part: the events and `GET /api/runs/{id}/making` show the last step and the drafts.
4. It knows which sentences have no audio. There is no progress while audio is made.
5. One request for all sentences that are sent.

## Rules that apply everywhere

- One local user. No accounts, social features, streaks, points or badges. Never promise a new lesson tomorrow.
- Plain, short English.
- Text contrast is at least 4.5:1.
- Every control shows a visible focus ring: 3 px outline in `--accent`, offset 3 px.
- Never carry meaning by colour alone. Statuses always have a word, an icon, or both (✓ Passed, ✗ Failed, … Checking, "Meaning changed").
- Don't invent data the app doesn't have. Mock data in the prototypes is listed at the end of this file.
- **Screens fit the window.** Lesson, Today states, How it was made and Tadoku are exactly one screen tall. Long content scrolls inside its own panel (text pane, side column, sentence list), never the whole page. Library, Words and Settings may scroll a little; long lists are paged, not endlessly scrolled.

## Tokens

Use your existing `tokens.css`. The prototype values match it exactly:

| Prototype name | tokens.css |
|---|---|
| bg, card, soft, text, muted, rule, track, accent | same names |
| onAccent | `--on-accent` |
| hl (sentence playing, changed parts) | `--highlight` |
| selBg (selected word) | `--selected` |
| warn / warnBg, ok / okBg, bad / badBg | `--warn` / `--warn-bg`, `--ok` / `--ok-bg`, `--bad` / `--bad-bg` |

Type sizes:
- Read text: `--text-ja-lg` (26 px), line height `--leading-furigana` (2.35). The original text in Read uses the same size and line height, so the two columns line up line for line.
- Translate sentences: `--text-ja-md` (22 px). The prototype used 23 px; use the token.
- Furigana: `--text-furigana`.

Width: `--width-page` (70 rem) is narrow for 1920. The prototypes use up to 105 rem (1680 px) for Library and Words, and 97.5 rem for Settings. Lesson, How it was made and Tadoku are full width with 64 px side padding. Consider adding `--width-page-wide: 105rem`.

Components, already built, as a reminder:
- **Buttons:** 44 px high, 8 px radius. Primary is filled with accent, secondary is an outline, plus a link-like style.
- **Fields:** a 16 px semibold label above, 12 px radius. Text areas grow with the text and have no resize handle. Selects have a chevron.
- **Level and rating:** separate buttons; the chosen one is filled, with `aria-pressed`. No radio circles.
- **Switches:** the knob uses `--on-accent`.
- **Tables:** horizontal rules only.
- **Tabs:** lesson steps and all other tabs share one underlined style, with a 3 px accent underline.

## App frame

The header has:
- "Japanese Daily Digest" on the left
- Today · Library · Words · Settings in the middle; the current page is bold and underlined
- a theme toggle on the right

## Today: the lesson (`Lesson.dc.html`)

Layout from top to bottom: lesson header, step tabs, step content (fills the rest), player bar (Read and Translate only).

**Lesson header:**
- Left side:
  - Meta line: "Today's lesson · Wikinews · made 20 December · Part 1 of 2".
  - The **original Japanese title only**, with no English title.
  - Optional labels: Part N of M, Harder than requested, and Length off target (both in warning colours), and "dev" (dashed outline) followed by "made with the cheaper development model".
- Right side:
  - The outlined "Originally published 12 March 2011 · 15 years ago".
  - "about N3" with a **why?** popover: "An estimate, not an official JLPT level. 92% of words are at N3 or below; 4 words are above."
  - Links to How it was made and **Make another lesson** (quiet).

**Steps:** 1 Listen · 2 Read · 3 Translate. There is no Rate step.

**Listen:** the text is hidden. A large player card sits in the centre of the screen:
- "Sentence 9 / 15" in large type, and a **Go to sentence** number field (only here).
- A sentence bar with one segment per sentence and gaps between paragraphs. It's decorative (`aria-hidden`); the current sentence is the tall segment.
- A position slider with `aria-valuetext` "Sentence 9 of 15".
- Speed 0.75× / 1× / 1.25×, Play all / One sentence, and prev / play / next.
- The voice credit "VOICEVOX:剣崎雌雄" and a keyboard hint.
- "Next: Read →".

**Player bar (Read and Translate):** prev / play / next, "Sentence 7 / 15", a wide slider, speed, mode and the voice credit. No Go to sentence.

**Keyboard:** in the player region, Space plays or pauses (except when a button, input, select or textarea has focus). Left and right arrows change sentence.

**Audio states:**
- **Some sentences have no audio:** hatched gaps in the sentence bar. A note reads "Sentences 9 and 12 have no audio. The player skips them" and offers **Generate missing audio**. When the current sentence has none, the note says "Sentence 9 has no audio." The bar shows "No audio: sentences 9 and 12".
- **No audio:** a card reading "The audio service was off when this lesson was made", with **Generate audio** and Go to Read. The bar shows the same message with Generate audio.
- **Making audio:** "Making audio…", with no progress number.
- **Still missing after Generate audio:** "The audio service didn't answer, so no audio was made." Show the raw error text (for example `connection refused (localhost:50021)`) and **Try again**.

**Read:**
- **Top bar:** the Furigana switch, the **Original text beside it** switch, and the hint "Point at an underlined word to look it up; click to keep it open."
  - The original is available at **every level**.
  - When the lesson has no original, the switch is disabled and the text beside it reads "The original text isn't available for this lesson."
- **Text pane:** fills the width and scrolls on its own; the playing sentence has `--highlight`.
  - With Original on, the pane splits into two columns, adapted on the left and original on the right, aligned by paragraph.
  - A header that stays visible as you scroll labels the columns "Adapted · about N3" and "Original · Japanese Wikinews, unchanged".
- **Word card:** a small card, 300 px wide, that floats over the text next to the word.
  - **Hover** shows it, **focus** shows it, **click** pins it (with a close button), and **Escape** or a click elsewhere closes it.
  - It contains the word, reading, meaning, "JLPT: about N3 (approximate)" and **Save word**, which toggles to Saved.
  - Position: below the word by default. Near the right edge it shifts left to stay inside the pane. Near the player bar it opens above the word. The logic is in `showCard()` in `Lesson.dc.html`.
- **Right column** (480 px), with Glossary and Grammar tabs:
  - **Glossary rows:** word, reading, meaning, level and their own **Save word** button. Clicking a row does not open the word card.
  - **Grammar:** collapsed notes showing the pattern and a short gloss; each expands to an explanation and an example.
- The attribution sits at the end of the text.

**Translate:**
- **Sentence list** (scrolls), one row per sentence: number, Japanese (furigana follows the switch), and a translation box beside it.
  - Under the box: **Reveal reference** or **Hide**, and "No feedback yet" for filled-in sentences.
  - Feedback shows under the box as "✓ **Meaning correct.** Different wording is fine." or "! **Meaning changed.** This changes the meaning: 担当者 is the person in charge, not the reporter."
  - Editing a sentence clears its feedback.
- **Actions column** (480 px):
  - "5 of 15 sentences translated".
  - **Get feedback on N translations**: N counts filled-in sentences with no feedback yet. It works without revealing any references.
  - **Reveal all references** / **Hide all references**, each disabled when there's nothing for it to do.
  - The note "A coach comments on meaning, not wording."
  - The Gemini privacy note: "Text you type here is sent to Google Gemini's free tier, which may use it to improve its products."
- **Feedback failed:** "Couldn't get feedback. The coach service didn't answer. Your translations are kept." with the error text and **Try again**.
- **Finish (at the bottom of the actions column):** "Done with this lesson?" and **Finish lesson**. Translating everything isn't required. After finishing:
  - "✓ Lesson finished. It's marked Done in your Library. You translated 5 of 15 sentences."
  - **How hard was it? Optional**: Too easy / Right / Too hard as pressed buttons; clicking again clears the choice.
  - The note "Development data for checking lesson quality. It doesn't change future lessons or your level."
  - Open Library and Back to the text.

## Today: other states (`TodayStates.dc.html`, prop `kind`)

| kind | What it shows |
|---|---|
| `empty` | "No lesson for today yet", a Source select (Wikinews, SCP Tale, Tadoku, Pasted text), level with a link to Settings, **Make today's lesson**, and a "What happens next" card |
| `another` | The same screen, titled "Make another lesson", noting that today's lesson stays in the Library |
| `paste` | Source is Pasted text: an inline paste sheet with title, text, live character count and the Gemini note. The button stays disabled until there's text |
| `waiting` | A pasted text is waiting: title, first lines, "645 characters · 15 sentences", pasted date, and **Paste a different text** |
| `generating` | A step list (Pick article, Split, Rewrite at about N3, Translate, Furigana, Audio), each with an icon and a word: Done, Working… or Waiting. **Each draft has two verdicts, Facts and Level** (✓ Passed, ✗ Failed or … Checking) with the reason. No times or percentages |
| `paused` | "The daily AI limit was reached. It resets at 09:00." and "Nothing resumes by itself." **Resume** is disabled with "Available at 09:00" under it, and the steps show where it stopped |
| `interrupted` | "Making the lesson stopped before it was finished." **Resume** continues from the step where it stopped |
| `failed` | The raw error text (for example `503 Service Unavailable`) and "usually not about the article", with **Try again** and **Choose another source** |
| `setup`, `setupfail`, `nokey` | One row per needed item (Dictionary, JLPT word list, AI key), each with a status word: Downloading, Ready, Missing or Download failed. Missing items get steps and **Check again**; a failed download gets its error and **Try again**. No percentages |

## Library (`Library.dc.html`)

- **Header:** title with the lesson count, and **Paste text**.
- **Paste text** opens a side panel, 960 px wide and full height, over the Library:
  - A large borderless title field.
  - The Japanese text on a sheet that fills the panel.
  - A live count ("645 characters · 15 sentences") and the Gemini note.
  - **Make lesson**, disabled while there's no text.
  - Escape, the close button or the backdrop closes it.
- **Search and filters:** **Search titles** (Japanese titles only), Source, Level and Status (New, Started, Done), a live result count, and **Clear**.
- **Done table:** Date · Title with labels on the same line · Originally published · Source · Level · Status chip. Paged at 9 rows, with Previous, numbered pages and Next.
- **Unfinished:** a separate section below, **collapsible** (`aria-expanded`). The same columns and filters, paged at 5.
- **Empty states:** "No lessons yet" and "No lessons match …", each with a clear-filters action.

## Words (`Words.dc.html`)

- Search (word, reading or meaning).
- A table paged at 11 rows: Word (row header) · Reading · Meaning · From lesson · Saved · Remove.
- Remove shows "Removed 発表. Undo".
- **Export CSV for Anki**. The CSV has **word, reading, meaning** only.
- **Empty state:** text beside a small picture of the word card with Save word.

## Settings (`Settings.dc.html`)

A two-column grid of cards, with Sources and credits full width below.

- **Level:** N4–N3–N2–N1 buttons.
- **Voice:** a select. **There's no "Play a sample".** When the audio service is off (`audioOff`), the select is disabled with: "The audio service is off, so the list of voices can't be loaded and the voice can't be changed."
- **Leave out these topics:** applies to every source except Tadoku. Checkboxes for sexual content and graphic self-harm.
- **AI budget today:** per model, "16 of 20 requests left", resets at 09:00.
- **Weekly rotation:** a placeholder marked "Not available yet".
- **Sources and credits.**
- **Possible future feature (`models` prop; not part of the app):** an "AI models" card with Writing and Checks selects.

## How it was made (`HowMade.dc.html`, prop `variant`)

- **Header:**
  - The title and a one-line summary.
  - Chips: "3 drafts" and "5 of 20 main-model requests".
  - **View trace in Langfuse ↗**.
  - **No total time.**
- **Left column, the pipeline:**
  - Each step shows its result, model, and requests and time. **Requests and time appear only for steps that use a model.**
  - The rewrite step lists each draft with its Facts and Level verdicts.
  - A line at the bottom totals the requests per model.
- **Right column, tabs:**
  - **Draft N:** the two verdict boxes, "Fixed in the next draft", and the full text with the problem words underlined (wavy, `--bad`).
  - **Original and final:** side by side, with the changed parts in `--highlight`.
- **`nolesson`:** a "✗ Stopped" banner with the error text. The failing step is marked; later steps say "Not reached". The last draft is "Not checked", and the last tab shows the original only.
- **`n1`:** Rewrite reads "Skipped: N1 lessons use the published text." There are no draft tabs, only the text.

## Tadoku (`Tadoku.dc.html`)

- **Steps:** Listen and Read only. **No rating**, no furigana, no word lookup, no translation.
- **Header:** "Tadoku Level 2 · the publisher's own scale", plus "Graded reader, shown as published · NPO多言語多読, CC BY-NC-ND 4.0".
- **Listen:** the narration player card: a large time, slider, −10 / play / +10, speed and the credit. Arrows skip 10 seconds.
- **Read:**
  - The PDF shown two pages at a time, using the full height. The page images are placeholders.
  - Previous, a "Pages 2–3 of 12" select and Next.
  - **Finish book**, which changes to "✓ Finished. Marked Done in your Library."
  - The narration bar sits at the bottom.

## Files in `prototype/`

| File | What it is |
|---|---|
| `Lesson.dc.html` | Today lesson. Props: `step`, `audio` (ready / partial / none / making / failed), `flags`, `why`, `orig`, `noOrig`, `demo` (word / right / bottom), `tdemo` (feedback / fail / done / rated) |
| `TodayStates.dc.html` | Today states, by `kind` |
| `Library.dc.html`, `Words.dc.html`, `Settings.dc.html` | Library, Words and Settings |
| `HowMade.dc.html` | How it was made |
| `Tadoku.dc.html` | Tadoku lesson |
| `Today*.dc.html`, `State*.dc.html`, `Library*.dc.html`, `Words*.dc.html`, `Settings*.dc.html`, `HowMade*.dc.html`, `Tadoku*.dc.html` | One-line wrappers that set props for each canvas frame. Read them to see which props make which state |
| `support.js` | Not included; it's the canvas runtime. The files are for reading, not for running outside the canvas |

## Mock data to replace with real data

- **Lesson text:** the 645-character lesson text is a continuation of the Wikinews story written for the design. Its "original" is a harder rewrite, also written for the design.
- **Furigana:** generated automatically, with corrections for 都, 方, 人 and 年.
- **Translations:** the English references and learner translations.
- **Glossary and grammar:** word meanings, approximate JLPT levels and grammar examples.
- **Library and Words content:** titles, dates and saved words.
- **Errors:** the error texts (`connection refused (localhost:50021)`, `503 Service Unavailable…`, `ECONNRESET…`).
- **How it was made:** request counts and times per step. Draft 1 and Draft 2 were made by putting the known faults back into the final text.
- **Placeholders:** the Langfuse link (`#langfuse-trace`), the Tadoku book title and pages, and setup instructions (they point to the README).

## Open questions from the design review

1. When a word's card is open, every place that word appears is highlighted. Keep that, or highlight only the word you pointed at?
2. Does the app have an example sentence for each grammar note?
3. Can the app report exactly where a run stopped (for example "Draft 2, level check")? Paused and Interrupted rely on it.
4. Does the app know which sentences are missing audio? Should "Making audio" show progress (for example "6 of 15")?
5. Translate: one request or several to the main model?
