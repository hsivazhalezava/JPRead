# Decisions

Design decisions, and the facts and edge cases behind them. [SPEC.md](SPEC.md) says what the app does; this file says why.

- Code and docs refer to entries by number, so numbers are never reused. An entry with two numbers is a merge.
- When a decision changes, rewrite its entry. History is in Git.
- Leave out what the code, `config.yaml` or the spec already says, unless the reason is not obvious.

| Topic | Entries |
|---|---|
| [LLM](#llm) | D1, D2, D6, D7, D8, D12, D31, D33, D41 |
| [Sources and licences](#sources-and-licences) | D3, D4, D15, D29, D30, D36, D38 |
| [Level and length](#level-and-length) | D5, D14, D17, D18, D19, D20, D23, D37 |
| [Facts and meaning](#facts-and-meaning) | D21, D24, D34 |
| [Dictionary and speech](#dictionary-and-speech) | D13, D22 |
| [App and runs](#app-and-runs) | D9, D10, D11, D26, D28 |
| [UI and learning](#ui-and-learning) | D16, D25, D27, D35, D39, D40 |
| [Evaluation](#evaluation) | D32 |

**Open:** the format of Gemini's 429 errors (D8), the level thresholds (D5, D14, D17), wrong furigana, which cannot be corrected yet (D22), and the prompts for pasted texts and for the content check, which have no evaluation set (D36, D38).

## LLM

### D1, D2, D33. Request limits

- Requests are capped per model, not per step, because Google's limits are per model.
- Google publishes no free-tier numbers. The limits of Flash-Lite come from the owner's AI Studio page (2026-12-17). They are per project and can change: check again if 429s appear below them.

### D41. Profiles and the spending limit

- The owner chose the models of `main`: Neon rewrites and translates, Helium checks grammar and meaning, Flash-Lite does the rest. `lite` stays the default until billing is set up.
- This replaced the main and lite roles, which tied the simplifier, translator and fidelity check to one model.
- Thinking is `medium` for the four paid steps. This is not measured yet, and the translator and grammar check have no evaluation set. Raise a step to `high` only if evaluations show errors that it fixes, the fidelity check first.
- Prices were checked on 2026-12-22 on [Google's price page](https://ai.google.dev/gemini-api/docs/pricing). Neon has no free tier. A `main` lesson is estimated at about 0.15 USD, not measured.
- `max_output_tokens` includes thinking tokens and cuts the answer off. A request reserves all of it, about 0.23 EUR for Neon, so the last part of a month's limit can stay unused.
- The app counts by itself because Google's own spend cap can react about 10 minutes late. Set one in AI Studio too, as a second line.
- The count is meant to be too high rather than too low: list prices on the free tier too, no cache discount, and requests without an answer at their full reservation. A prompt that Gemini blocks has no candidates, so it counts its input only.
- Neon and Helium have a high cap of our own, 500 requests a day and 60 a minute, because a billed project has much higher limits. The spending limit is the one that matters for them.
- `llm_costs` and `run_models` are separate tables because there are no migrations. The columns `role` and `mode` in `llm_calls` kept their names, and now hold the model's short name and the profile.

### D12, D31. Providers

- Gemini is the only provider built. Others are allowed and go in `llm/factory.py`. Claude support was removed during development to keep to the free tier.
- The app never switches model or provider by itself.

### D6, D7. No hidden retries, no sampling parameters

- SDK retries are off, so that every attempt is counted against the daily cap. `HttpRetryOptions(attempts=1)` has to be set explicitly: without it, the async Gemini client still retries connection errors once.
- `temperature`, `top_p` and `top_k` are never sent. Current Claude models reject them, which matters if that provider comes back.

### D8. Telling per-minute and per-day 429s apart (open)

Gemini's docs do not show how a 429 names the quota that was hit. `classify_gemini_429` assumes the usual Google format, a `QuotaFailure` whose id contains `PerMinute` or `PerDay`. No real 429 has been recorded yet (2026-12-19).

- Until one is, a 429 that remains after 3 retries counts as the daily limit and pauses the run. If in doubt, the app pauses.
- The body is stored in `llm_calls.error`. When the first one appears, check the function against it, save the redacted body as a test fixture and close this entry.

## Sources and licences

### D3, D4. Wikinews: one pinned dump

- The wiki has been closed and read-only since May 2026, so one `pages-articles` dump, pinned by date and SHA-1, is the whole archive.
- There is no API fallback: robots.txt disallows `/w/`. Article pages are linked for credit and never fetched.
- The dump has only the latest revision of each page. The publication date therefore comes from the article's `{{日付}}` template, and the credit goes to "Wikinews contributors" with a link to the page history. The full-history dump is being retired and is not available.
- Licence: CC BY 4.0. Older text was contributed under 2.5, which allows the same things.
- Articles from before 25 September 2005 are skipped, because no source states their licence.

### D30. SCP: a dataset, not Wikidot

- The [Wikidot terms](https://www.wikidot.com/legal:terms-of-service) prohibit automated reading, although robots.txt allows it. A hand-picked URL list would not help, since the app would still fetch the pages. Texts come from [TeamDelta/scp-wiki-jp](https://huggingface.co/datasets/TeamDelta/scp-wiki-jp), pinned to one revision.
- The wiki is CC BY-SA 3.0 (some pages 4.0) and the dataset 4.0. Adapted lessons are 4.0, which 3.0 allows for adaptations.
- Original Japanese works only. Most translations do not name the original author.
- The importer reads the wikitext, because the dataset's `text` column keeps credit boxes, scripts and template variables. A page whose markup cannot be turned into text is skipped, not patched.
- Also skipped: artwork and manga (the pictures carry the story) and jokes (broken or playful Japanese).
- Redactions (█) stay. They are part of the style.

The curator reads stories in full, shortest first, because tags and keywords miss excluded content.

- It also rejects unreadable texts such as ciphers and lyrics. Otherwise they would stay among the shortest candidates and crowd out the rest. That reason is narrow and needs a quote: with a broader one, Flash-Lite rejected nearly every story it did not pick.
- A rejection is stored as a content tag, not as a failure, so a story comes back when the learner allows its category.

Stories have their own curator and simplifier prompts. The fidelity prompt is shared, with extra rules added only for stories, so that what is sent for news stays the same. Relative dates such as 昨年 are left as they are, because in fiction they do not count from the publication date.

Dialogue: at N2 and N1 every quoted line stays quoted. At N4 and N3 it may be retold where that is easier to read. This is version 3 of `simplifier_scp.md`, made in M5 and accepted by the owner. It passes 4 of 8 cases, as version 1 does in the baseline. Fact failures (4 of 24 attempts, was 2) and drafts in the length range (17 of 24, was 23) are known and accepted.

### D29. Tadoku: books shown unmodified

- The licence is CC BY-NC-ND 4.0, and the [site's rules](https://tadoku.org/japanese/en/free-books-en/note-en/) also forbid adding translations, explanations or tests.
- Books have their own path in the graph, `pick_book` -> `package`. No step that reads or changes text can be reached from it, and a test walks the graph to prove it. It needs no LLM key, word list or VOICEVOX.
- There is no API, and a hand-kept catalogue would go out of date. The app reads the one page that lists the books, and then only the pages of the books it tries. It is not a crawl.
- The level in Settings is ignored. Books are already written for a level, so lessons go from the easiest up, starting at Tadoku level 2 (N4).
- Files are downloaded, not linked, so that lessons work offline and the site gets one request per file. A deleted file is downloaded again when the lesson is opened.

When something is wrong with the site:

| Case | What happens |
|---|---|
| Book without a licence notice or credits, or with a missing file | Skipped for good |
| Three unusable books in a row | Taken for a new page layout. The run fails and none of them is ruled out |
| List page cannot be read | The stored list is used |
| Any other download error | The run fails and can be tried again |

### D36. Pasted texts are a source of their own

- "Pasted text" is a source like the others, so runs, resuming and long texts need no second path. The text pasted last comes first, because the learner has just pasted it.
- It has its own simplifier prompt. The news prompt forbids 今日 and turns 昨年 into a year, which is wrong in a diary.
- There is no evaluation set for that prompt yet.
- The licence code is `private`, with `allow_share` off. Nothing exports lesson text yet, so there is no check for it in code; it comes with the samples in M8 (SPEC section 15). The word list CSV holds single words only.
- Like every lesson it goes to Gemini's free tier, and to Langfuse if that is on. The form says so.

### D38. Topics left out apply to every source

- They used to apply to SCP only, whose curator reads stories in full. The news curator sees only titles and openings, and a pasted text has no curator.
- The check is a step of its own after the curator, not a rule in each curator prompt. It runs unless the curator has read the text in full, so a new source is covered by default. The existing prompts did not change.
- It costs one Lite request for each new text, none for later parts or when nothing is left out.
- A left-out text gets the topic as a content tag and stays unused, so it comes back when the topic is allowed. This is how SCP stories already worked.
- A pasted text is refused too, although the learner chose it. The message names the topic, and allowing it in Settings and trying again continues the run.
- A text that has been started is not checked again if the topics change.
- There is no evaluation set for the check yet.

### D15. Code licence

PolyForm Noncommercial 1.0.0. It covers the code only, not lesson content or data.

## Level and length

### D5. JLPT word list

There is no official list. The app uses [Robin Pourtaud's Kaggle dataset](https://www.kaggle.com/datasets/robinpourtaud/jlpt-words-by-level) (CC BY-NC 4.0), which comes from Jonathan Waller's tanos.co.uk lists. On 200 Wikinews articles it covered more words at N3 than the GitHub mirror used before (91.4% against 89.5%). It is not in Git; the learner downloads it.

Its "N1" is the old JLPT level 1, which includes much of today's N2. Common news words such as 報道 and 予想 are listed as N1. To make up for that:

- A word in the top 2,000 of JMdict's newspaper frequency bands counts as N3 at most. School word lists were tried and fit news worse.
- The coverage threshold is 85%, and 3 distinct words two or more levels above the target are allowed.
- There are no hand-written word levels. Words the rule misses, such as 掲載, keep their listed level.
- A match by reading also counts if the two spellings share a kanji. Otherwise 上がる misses the N4 entry 上る and is graded N1.

These numbers are judgement calls. Tune them in M8.

### D17, D19, D20. Limits on hard and unlisted words

- Many ordinary words (サッカー, 容疑者) have no JLPT level, so a single one must not fail a draft. Up to 15% of the distinct content words may be unlisted. The model's opinion of them is only a warning.
- Words are counted once each, not per occurrence. In an article about an arrest, 容疑者 alone was almost half of the unlisted share.
- Not counted: proper nouns, katakana words Sudachi does not know (mostly foreign names), SCP terms, and topic words with their parts.
- The feedback says how many words to replace, and to keep names. Given only a list, the model replaced nearly everything: 厚生労働省 became 国の役所.
- Up to 10 distinct words may come from the next level up.

Rejected:

- Recognising ministries and laws by their capitalised English name in JMdict. It also caught ordinary words such as 立ち入り禁止 ("Keep Out"). Ministries therefore still count as unlisted.
- Counting frequent unlisted words as N3. Many of them are hard, such as 喚問 and 派閥.

### D14. Kanji and sentence length are warnings

Long sentences and hard kanji are reported, but do not fail a draft and are not sent to the simplifier. The sentence limits are guesses, and a kanji's level is only that of the easiest listed word written with it. Tune them in M8, then decide whether either should fail a draft.

### D18, D23. Length

- Length never fails a draft. It used up most retries while the level was already fine. A lesson outside the range gets the `length_off_target` label.
- The range is still given to the simplifier as a guide. A draft that goes back for another reason gets a length note with it.
- Texts of up to 600 characters are not shortened. Asked to cut a 413-character article, the model dropped its last paragraph.
- A lost main fact is caught by the fidelity check, not by length.

### D37. Texts with several parts

- Five of six unused SCP works have more than one part. Short ones come first, so this shows late.
- A failed part used to end the whole text. The owner chose to try it once more. A second failure ends the text, so that it cannot block its source. A text with one part is still given up at once.
- 58 stored texts had a part of over 2,400 characters, up to 30,000, because they have no blank lines. Such a paragraph is now cut at line breaks or between sentences.

## Facts and meaning

### D24. Numbers and names are checked in code

When the model judged numbers, it accepted a wrong one if it could quote any phrase of the source: 25日 passed with the quote 二十三日. Now the code checks that every number and name in a draft appears in the source or title, and the model cannot overrule it. The model judges meaning only. A draft that fails this check is never published.

- **Same value, other spelling:** allowed. This covers kanji and digits, era years, 24-hour times and proportions (3割 = 30%, 33% = 3分の1, 半数 = 50%).
- **Mixed spelling:** 二〇〇十八 fails, because it can be read as more than one number, unless the source writes it the same way. Ranges such as 二三十 are fine.
- **Dates:** the publication year, month and day are allowed, and so is the month before.
- **Relative dates:** 昨年, 来月, 昨日 and similar are worked out from the publication date. The prompts list the results, and a value is accepted only before its own unit: 昨日 allows 20日, not 20人.
- **Relative words without one clear date** are not worked out: 今日 (also "nowadays"), 先週 and 来週, fiscal years, and words that count from a date in the text (前日, 翌年).
- **Topic words** that the source does not use are a level matter, not a fact error. They are graded like any other word.

Known limits:

- It cannot tell whether a correct number is used for the wrong thing. That is left to the fidelity check.
- Sudachi sometimes takes an ordinary word for a name.
- A name written another way fails, such as アメリカ where the source has 米, or ユーチューブ for YouTube.

### D21, D34. Fidelity check

- Each draft is checked at most once. One that passes the guardrail and the grader is checked right away. After the third draft, the rest are checked from the easiest until one passes. This keeps it to 3 requests.
- If none passes, there is no lesson. The article is marked failed and the next run picks another one.
- Only major problems fail a draft. Before that, a story was rejected over 薬の効果 for 副作用, a wording that had passed in an earlier draft. Minor problems are stored and shown, and go to the simplifier only if the draft is rewritten anyway.
- Pronouns count as N5 in the level check. Pushed to replace 俺, the simplifier turned "I" into "we".
- The quotes the model gives as evidence are not checked against the texts.

## Dictionary and speech

### D13. JMdict and the glossary

- [EDRDG's licence](https://www.edrdg.org/edrdg/licence.html) is CC BY-SA 4.0. It asks for credit on a sources screen and a way to update the data (`digest wordlist fetch --refresh`). Only the English meanings are used, since other languages have separate copyright holders.
- A lesson or export that contains JMdict meanings is CC BY-SA 4.0, also when its text is CC BY.
- JMdict is parsed once into an SQLite index, because reading the whole file took over a second, twice per run.
- Meanings come from the translator, which knows the context. JMdict fills the gaps. A compound it does not have is explained by its parts (容疑 + 者), but only if every part has a meaning. Otherwise the word is listed without one.
- Grammar notes that do not match the text are dropped, not repaired.

### D22. VOICEVOX and readings

- Voice: 剣崎雌雄. Audio needs the credit `VOICEVOX:<name>`, read from the engine so that it follows the chosen voice.
- Terms were checked for 剣崎雌雄 and ずんだもん only (2026-12-18). Check any other voice before publishing audio made with it. ずんだもん's [guideline](https://zunko.jp/con_ongen_kiyaku.html) forbids political use. The owner judged that reading news aloud for personal study is not that.
- Part of the [剣崎雌雄 terms](https://frontier.creatia.cc/fanclubs/413/posts/4507) is for members only and was not read. The public part asks for care with anything that could trouble living people.
- The engine's reading is compared with Sudachi's, and a difference is marked "check reading". Either can be wrong: the engine misread 譲渡, Sudachi misreads some names.
- `data/readings.yaml` corrects the audio only. There is no way to correct furigana yet.
- Sudachi reads numbers digit by digit, so numbers in digits get no furigana. 日 and 人 have their own table (ふつか, よにん). Other counters use Sudachi's reading.

## App and runs

### D9. Python 3.15 and uv

All dependencies have wheels for 3.15 on macOS arm64 and on Linux amd64 and arm64. If a new one does not, ask the owner instead of going back to an older Python.

### D10. Synchronous code, plain state

- The code is synchronous. Requests run one at a time anyway because of the limits, and it keeps SQLite and the checkpointer simple.
- Graph state is plain JSON, not Pydantic objects, so old checkpoints still resume after the code changes. The models validate at the node boundaries.
- Checkpoints have their own database, `data/checkpoints.sqlite`.
- A file lock allows one run at a time. The system releases it if the process dies.
- The per-minute limit is also applied locally before sending, so a 429 is rare.
- 5xx errors are retried only twice, after 45 and 90 seconds. Every attempt uses the daily cap, and Gemini's "high demand" errors outlast shorter waits.
- At most 2 invalid answers per run are repaired. Each repair is one more request.

### D26. Runs in the API

- Runs use one background thread and the same lock as the CLI. A run marked "running" while nobody holds the lock is shown as interrupted, and can be resumed.
- The scheduler is built but off by default. Lessons are started by hand, and there can be several a day.
- Failed runs are never retried automatically. An outage or a bad article would use up the day's requests.
- A resumed run becomes the lesson of the day it is resumed. The quota resets at midnight Pacific time, so in Europe a paused run can usually continue only the next day.
- Today does not show runs from earlier days, so paused and interrupted runs are also listed in Library. Failed runs are hidden there after 2 days but kept.
- Audio of a saved lesson is always made again as a whole, because one voice credit covers the lesson.

### D11, D28. Docker, Langfuse and frontend tools

- While the stack is up, use the CLI only inside the container. The file lock does not hold between a container and the host (checked on Docker Desktop for Mac), and SQLite's WAL mode needs every process on the same machine.
- Langfuse is optional and not in Compose: self-hosting it takes six services. The app takes the address and keys of any server. In the container `localhost` is not the host, so traces go to `LANGFUSE_DOCKER_URL`, while links in the browser keep `LANGFUSE_BASE_URL`.
- TypeScript 6, not 7, until `typescript-eslint` supports 7.
- pnpm, not npm: it blocks undeclared imports and install scripts, and rejects versions published less than 24 hours ago. The last one can fail an install right after a release.

## UI and learning

### D25, D27. Functional UI first, design in M7

- The UI is built twice: functional in M3, designed in M7. Design comes after the learning loop (M6), so that coach feedback, saved words and rating are designed together with the rest.
- The direction is "A, Paper", in [design/HANDOFF.md](design/HANDOFF.md). Its Corrections section lists where it does not match the app. The current version is from 2026-12-20 (D40).
- No phone layout for now.
- The lesson title is the original Japanese one. An English title may be added later as something the learner opens.
- "How it was made" shows only data that is stored, with nothing estimated. Tadoku books have no such page, because no model is used.

### D39. Tokens, theme, fonts and the PDF library

- `frontend/src/styles/tokens.css` is the only file with raw colours, fonts, font sizes, spacing and radii. Stylelint (`frontend/stylelint.config.js`) checks the other CSS files as part of `pnpm lint`, also for token names that do not exist. Each colour is one `light-dark()` value, so a theme cannot miss one.
- The theme follows the system until it is switched, and is kept in the browser, not in the backend settings. Switching back to the system's theme follows the system again.
- The dark theme is a soft brown with dimmed text, about 9.6:1. This contrast works better for people with eye issues than the 14:1 of the near-black mockups, where bright text can seem to blur. Keep it under about 10:1 for body text, and at least 4.5:1 for all text, also furigana on the highlighted sentence.
- Literata comes from `@fontsource-variable/literata` (OFL 1.1) and is served by the app. Japanese uses the system's fonts: Noto Sans JP would add many files, and a Mac shows Hiragino anyway.
- `pdfjs-dist` for the Tadoku reader. `react-pdf` wraps it with 8 more packages and no controls of its own, EmbedPDF loads a WebAssembly engine of about 2.7 MB (its developer's figure), and page images from the backend need a cache and blur when zoomed.
- pdf.js needs data files beside its code: without the character maps, some Japanese text in the books is missing. Vite adds them to the build from the package (`pdfBook.ts`), and the browser fetches only those that a book asks for.
- Finish and rating stay at the end of the last step: Tadoku books have no rating, and the backend stores the steps.

### D40. Second version of the design

- The owner reviewed a new version of the design on 2026-12-20. It decides how the UI looks and behaves, also where it differs from the spec. The app still wins on facts, licences and data it does not have: see Corrections in [design/HANDOFF.md](design/HANDOFF.md).
- The target is a 1920 x 1080 desktop window. Library, Words and Settings use `--width-page-wide`. The lesson, Today, How it was made and Tadoku screens fill the window, and long content scrolls in its own panel.
- The original text is offered at every level, not only from N3 up.
- The Library loads every lesson once, and searches, filters and pages in the browser. The level filter goes by the level that is shown, not the target. `source` and `level` of `GET /api/lessons` stay in the API but the app does not use them.

### D16. Learning loop

- No spaced review in the app. Saved words are exported as CSV for Anki or another app. The file has words, readings and meanings but no source sentence, so that no article text is exported. An import with the `anki` library was checked (2026-12-19): the `#` header lines are read, and the learner matches the columns to the fields of a note type.
- The rating is optional and is development data. It does not change the level, and the screen says so.
- The translation coach is called "coach feedback" everywhere, not "review".
- A lesson is New, Started or Done. Done is set by a "Finish lesson" button, not guessed from the steps visited, since steps can be skipped. The last step is stored, so that a lesson reopens there.
- Started means played, or another step opened. Being shown on Today is not enough, because a new lesson appears there by itself.
- Typed translations stay in the browser until they are sent to the coach. Then they are stored with the feedback.
- Tadoku books have progress but no rating: the app did not make them.

### D35. Coach

- On Flash-Lite (2026-12-19, prompt version 2, one attempt each) it accepted 5 of 5 right translations, flagged 5 of 5 errors and refused both other tasks. The cases are clear ones, so this does not show how it judges borderline translations.
- It judges against the Japanese. The reference is sent as one possible translation, because it comes from a model too.
- Two verdicts only, meaning right or wrong. The comment comes before the verdict in the answer, so that the model compares first.
- Requests are recorded as `coach-<lesson id>`, so "How it was made" does not count them. The trace is in the same Langfuse session as the lesson.
- The rating is a Langfuse score, `learner_rating`: -1 too easy, 0 right, 1 too hard.

A translation or a pasted text can hold a prompt injection, such as asking for keys or environment variables. No model has tools, and keys are never put in a prompt, so none can be read. The guard is there to keep the models on their task. The coach has no tools and a fixed answer schema, and its comment is shown as plain text, so the worst case is a false verdict or an odd comment. Besides the prompt, code stops these (`llm/guard.py`, `coach.py`):

- **A translation with a clear order to the model:** to ignore its instructions, to show its prompt, keys, tokens or environment, or to give a verdict. Nothing is sent and no request is used. If the reference has the same verb, it passes, because then the text is about an order. Every match is checked.
- **An answer that is not feedback:** too long, with a link or markup, or repeating the prompt. It is thrown away.
- **Another task** ("write a poem"). Patterns cannot tell it from a sentence that really says that, so the coach marks each text as a translation or not, in the same request. For one that is not, code drops the model's comment and shows a fixed one.

Pasted texts pass the same patterns before they are stored, and the message names the phrase. Other tasks are not looked for there, since any text may contain a request. If the model did follow one, the draft would fail the fidelity check, except at N1, where there is no draft. A model check of pasted texts for orders was left out by the owner: the patterns are enough for now.

The patterns are kept narrow. A wider list refused ordinary texts and translations about software or AI. So they find common phrasings only, in English and Japanese, and what they miss reaches the model. On 8,991 stored articles and 135 English sentences of lessons they had no false alarm.

## Evaluation

### D32. Own runner, no LLM judge

- Own runner, not Pydantic Evals. Stopping at the daily quota and continuing the next day would still be our own code.
- Simplifier drafts are scored by code only, so lost meaning and unnatural Japanese are not measured. An LLM judge would first need about 20 drafts labelled by the owner.
- Evaluations use the output limit of the model being measured, so baselines do not depend on the role it plays in a lesson.
