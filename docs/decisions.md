# Decisions

Design decisions, and the facts and edge cases behind them. [SPEC.md](SPEC.md) says what the app does; this file says why.

- Code and docs refer to entries by number, so numbers are never reused. An entry with two numbers is a merge.
- When a decision changes, rewrite its entry. History is in Git.
- Leave out what the code, `config.yaml` or the spec already says, unless the reason is not obvious.

| Topic | Entries |
|---|---|
| [LLM](#llm) | D1, D2, D6, D7, D8, D12, D31, D33 |
| [Sources and licences](#sources-and-licences) | D3, D4, D15, D29, D30 |
| [Level and length](#level-and-length) | D5, D14, D17, D18, D19, D20, D23 |
| [Facts and meaning](#facts-and-meaning) | D21, D24, D34 |
| [Dictionary and speech](#dictionary-and-speech) | D13, D22 |
| [App and runs](#app-and-runs) | D9, D10, D11, D26, D28 |
| [UI and learning](#ui-and-learning) | D16, D25, D27 |
| [Evaluation](#evaluation) | D32 |

**Open:** the format of Gemini's 429 errors (D8), the level thresholds (D5, D14, D17) and wrong furigana, which cannot be corrected yet (D22).

## LLM

### D1, D2, D33. Models and limits

- Main role: `gemini-4-hydrogen`. Lite role: `gemini-3.5-flash-lite`. Both are free on the free tier; Gemini 4 Neon is paid only.
- `mode: dev` runs both roles on Flash-Lite, because the main model allows only 20 requests a day. A worst-case lesson needs 9 of them, so one full rerun fits.
- Requests are capped per model, not per role, because Google's limits are per model.
- Google publishes no free-tier numbers. The limits in `config.yaml` come from the owner's AI Studio page (2026-12-17 and 2026-12-19). They are per project and can change: check again if 429s appear below them.
- The main role may write 32,768 tokens, because thinking tokens count towards the output on Gemini 4. Flash-Lite stays at 8,192.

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
- The direction is "A, Paper", in [design/HANDOFF.md](design/HANDOFF.md). Its first section lists where it does not match the app.
- No phone layout for now.
- The lesson title is the original Japanese one. An English title may be added later as something the learner opens.
- "How it was made" shows only data that is stored, with nothing estimated. Tadoku books have no such page, because no model is used.

### D16. Learning loop (M6)

- No spaced review in the app. Saved words are exported as CSV for Anki or another app. The file has words, readings and meanings but no source sentence, so that no article text is exported.
- The rating is optional and is development data. It does not change the level, and the screen says so.
- The translation coach is called "coach feedback" everywhere, not "review".
- A lesson is New, Started or Done. Done is set by a "Finish lesson" button, not guessed from the steps visited, since steps can be skipped. The last step is stored, so that a lesson reopens there.
- Until M6, typed translations stay in the browser.

## Evaluation

### D32. Own runner, no LLM judge

- Own runner, not Pydantic Evals. Stopping at the daily quota and continuing the next day would still be our own code.
- Simplifier drafts are scored by code only, so lost meaning and unnatural Japanese are not measured. An LLM judge would first need about 20 drafts labelled by the owner.
- Evaluations use the output limit of the model being measured, so baselines do not depend on the role it plays in a lesson.
