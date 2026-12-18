# Mockup prompt

For Lovable, or Claude with artifacts. Paste everything below the line. The output is a design reference for M7 (D25); its code is not reused.

---

Design a clickable prototype of a web app for learning Japanese. Use mock data only, with no backend. This is a design exploration: I care about layout, typography, hierarchy and interaction, not about the code.

## The product

"Japanese Daily Digest" prepares one Japanese reading lesson a day for a single learner (between JLPT N4 and N3, aiming for N2). It takes an openly licensed text (a news article, a short horror story, or a graded reader book), rewrites it at the learner's level, and adds audio, furigana, a glossary and English translations. It runs locally for one person: no accounts, no login, no social features, no gamification (no streaks, points or badges).

The feel should be a calm, focused reading tool, closer to a good e-reader or dictionary app than to a language-learning game. Japanese text is the main content and must be large and comfortable to read, with room above each line for furigana.

## Screens

Navigation between: Today, Library, Words, Settings. "How it was made" opens from a lesson.

### 1. Today

A lesson moves through steps. The learner can go back and forth between them freely:

1. **Listen.** Text hidden. Audio player: play all, or one sentence at a time; previous/next sentence; speed 0.75x / 1x / 1.25x. Shows which sentence is playing (for example "3 / 12"). Voice credit shown small in the player: "VOICEVOX:剣崎雌雄".
2. **Read.** Japanese text shown, furigana toggle, the sentence currently playing is highlighted. Tapping a word shows its reading, meaning and approximate JLPT level, with "Save word". A glossary list of harder words. 2-4 short grammar notes. For N3 and above, an option to show the original (unsimplified) text beside the adapted one.
3. **Translate.** For each sentence, the Japanese and a text box for the learner's English translation. The reference English stays hidden until they submit or press "Reveal". Then "Get feedback" sends all translations to a coach, which comments on meaning, not wording (show one comment as "meaning correct, different wording is fine" and one as "this changes the meaning: 担当者 is the person in charge, not the reporter"). A small note beside the boxes: "Text you type here is sent to Google Gemini's free tier, which may use it to improve its products."
4. **Rate (optional).** Too easy / Right / Too hard. Explain on screen that this is development data for evaluating quality and does not change future lessons or the level. Skipping it must look normal, not like an unfinished task.

Header of the lesson: title, source, "about N3" level (never presented as an official level; a small "why?" can show the reasons: 92% of words at N3 or below, 4 words above), "Part 1 of 2" when the text is split, and the original publication date shown prominently, so an old news article does not look like current news. Labels that may appear: "harder than requested", "dev" (generated with the cheaper development model), "check reading" on a sentence whose audio reading may be wrong.

Footer: attribution, for example "Adapted for language learners from 「東京都、公園のごみ分別ルールを変更」, Japanese Wikinews, CC BY 4.0. Originally published 12 March 2011."

Other states of Today, each needs a design:
- **Generating:** the lesson is being made, with live progress through these steps: pick article, split, simplify, fact check, level check, fidelity check, translate, furigana, audio. A draft can go back to "simplify" up to 3 times, so the progress view must handle loops (for example "Draft 2: 4 words were too hard, simplifying again").
- **Paused:** the daily AI quota ran out. "Today's lesson will continue at 09:00 (when the daily limit resets)."
- **No audio:** the audio service was off. A "Generate audio" button instead of the player.
- **Failed:** no draft kept the facts right. "No lesson from this article. Try another one."
- **First start:** dictionaries are being downloaded and imported (progress bar), or the JLPT word list is missing (instructions to download it by hand).

### 2. Tadoku lesson (variant of Today)

Graded reader books shown unmodified: a PDF page viewer (use a placeholder page image) with page navigation, plus an audio player for the book's narration. Only Listen and Read; no furigana toggle, word lookup, translation or highlighting. Level label uses the publisher's own scale ("Tadoku Level 2"), not JLPT. Credit: "NPO多言語多読, CC BY-NC-ND 4.0".

### 3. Library

Past lessons as a list: date, title, source (Wikinews, SCP Tale, Tadoku, Pasted text), level, status (finished, partly done, failed). Filter by source and level. A "Paste text" action to make a private lesson from the learner's own text.

### 4. Words

Saved words in a table: word, reading, meaning, lesson it came from, date saved. Remove a word. "Export CSV for Anki". No review or flashcards in the app.

### 5. Settings

- Level: N4 / N3 / N2 / N1
- Weekly rotation: which source on which day (Mon/Wed/Fri Wikinews, Tue/Thu/Sat SCP Tale, Sun Tadoku)
- Voice
- Content exclusions for horror stories (checkboxes: sexual content, graphic self-harm)
- Remaining AI budget today, per model: "Gemini 3.8 Flash: 16 of 20 requests left", "Gemini 3.5 Flash-Lite: 488 of 500 left", resets at 09:00
- Sources and credits (JMdict / EDRDG, VOICEVOX, Wikinews, SCP Foundation, Tadoku)

### 6. How it was made

Per lesson, shows how the AI agents produced it. This screen is shown off in a portfolio, so it should explain the pipeline to someone who has never seen it, at a glance. Show:
- The pipeline as a diagram or timeline, with each step's result and time.
- Each draft side by side or as tabs, with what was wrong and how the next draft fixed it:
  - Draft 1: level check failed. Words too hard: 施行 (N1), 分別 (N1), 担当者 (N2). 81% of words at N3 or below, needs 85%.
  - Draft 2: fact check failed: "2万" is not in the source.
  - Draft 3: passed the level check (93%), passed the fidelity check.
- Original text next to the final text, with changed parts highlighted.
- Model used per step, requests used (5 of 20 main-model requests), and a "View trace in Langfuse" link.

## Sample lesson content

Use this for the Read and Translate steps. Wikinews, N3, part 1 of 1, originally published 12 March 2011.

1. 東京都(とうきょうと)は、来年(らいねん)の春(はる)から公園(こうえん)でごみを分(わ)ける新(あたら)しいルールを始(はじ)めると発表(はっぴょう)しました。
   "Tokyo announced that from next spring it will start new rules for sorting rubbish in parks."
2. 公園(こうえん)には、燃(も)えるごみとプラスチックを入(い)れる箱(はこ)が置(お)かれます。
   "Boxes for burnable rubbish and for plastic will be placed in the parks."
3. 都(と)の担当者(たんとうしゃ)は「みんなできれいな公園(こうえん)を守(まも)りたい」と話(はな)しています。
   "A person in charge at the city said, 'We want everyone to keep the parks clean together.'"

Readings are in brackets; render them as furigana with `<ruby>`/`<rt>`, not in brackets.

Glossary: 発表 (はっぴょう, announcement, N3), 担当者 (たんとうしゃ, person in charge, N2), 守る (まもる, to protect, keep, N3), プラスチック (plastic, no JLPT level).

Grammar notes: 〜と発表しました (reported speech: "announced that ..."), 〜られます (passive: "will be placed").

## Requirements

- Japanese font stack: "Hiragino Sans", "Noto Sans JP", "Yu Gothic", "Meiryo", sans-serif. Japanese at least 20px in the Read view, line height that leaves room for furigana.
- Works at phone width (360px) and on desktop. Show both.
- Light and dark themes.
- The player is fully usable by keyboard (space to play/pause, arrows for previous/next sentence), with visible focus.
- Text contrast meets WCAG AA.
- English UI text, plain and short.

## What I want back

Three distinct visual directions for the Today screen (Read step) at desktop and phone width, so I can compare them. Then, for the direction I pick, the remaining screens and states.
