# Decisions

Results of the **VERIFY** items in SPEC.md, and other decisions that are not obvious from the code. Each entry states what was checked, where, and when.

Status values: **Verified** (checked against a primary source), **Partly verified** (some parts could not be checked from here), **Open** (needs the owner's decision or access).

---

## D1. LLM defaults, dev mode, per-model limits

Date: 2026-12-17. Status: decided by the owner.

- Default provider is Gemini: `gemini-3.8-flash` for `LLM_MAIN`, `gemini-3.5-flash-lite` for `LLM_LITE`.
- `LLM_MODE=dev` runs both roles on the lite model and provider.
- `MAX_DAILY_REQUESTS` is enforced per model, not per role.
- Claude was dropped on 2026-12-17 (D12).
- `config.yaml` keeps `mode: dev` while in development, until M2 is stable (owner, 2026-12-17).
- A worst-case normal lesson (9 main-model requests of 20 a day, so one rerun fits) is accepted.

Details are in SPEC.md section 7.

## D2. Gemini free-tier limits and model IDs

Date: 2026-12-17. Status: **Verified** by the owner in AI Studio.

The owner's project rate-limit page, read on 2026-12-17:

| Model | RPM | TPM | RPD |
|---|---|---|---|
| Gemini 3.8 Flash | 5 | 250K | 20 |
| Gemini 3.5 Flash-Lite | 15 | 250K | 500 |

These match the third-party reports below and are the defaults in `config.yaml`. TPM is recorded but not enforced, because one lesson part is far below it.

Also checked:
- [AI Studio models page](https://aistudio.google.com/docs/models): `gemini-3.8-flash` and `gemini-3.5-flash-lite` are listed as stable model IDs with no suffix and no deprecation date.
- [AI Studio rate limits page](https://aistudio.google.com/docs/rate-limits): "Rate limits are applied per project, not per API key." "Requests per day (RPD) quotas reset at midnight Pacific time." The page gives no free-tier numbers for either model and sends readers to their project's limits in AI Studio.

- Third-party reports from October 2026 ([imisofts](https://imisofts.com/blog/gemini-api-free-tier-limits/), [aifreeapi](https://www.aifreeapi.com/en/posts/gemini-api-rate-limits-per-tier)).

Limits are per project and can change. Recheck AI Studio if 429s appear below these numbers.

## D3. Wikinews (ja) access

Date: 2026-12-17. Status: **Verified**.

- The project is closed and read-only. All Wikinews editions closed 4-6 May 2026 ([T421796](https://phabricator.wikimedia.org/T421796)); the ja main page says "ウィキニュース全言語版は2026年5月4日をもって閉鎖されました。"
- [dumps.wikimedia.org/jawikinews](https://dumps.wikimedia.org/jawikinews/) still publishes monthly dumps, from 20260301 to 20261201. Since the wiki is frozen, they should all contain the same content.
- [ja.wikinews.org/robots.txt](https://ja.wikinews.org/robots.txt) has `Disallow: /w/` for `User-agent: *`. The only API exception is `action=mobileview`. `/wiki/` article pages are allowed.

Decision:
- Import from the `20261201` `pages-articles` dump only, pinned by date and SHA-1 (`22e0f2bb5bd49ad52853fb498cfaafa9491bef3f`, from `dumpstatus.json`). Download once with an identifying User-Agent.
- Drop the MediaWiki API fallback from the spec. The dump is complete, and robots.txt disallows the API.
- Link to `/wiki/<title>` pages for attribution only; never fetch them.

Found during M1 (2026-12-17):
- The full-history dump (`pages-meta-history`) returns 404. Wikimedia is retiring the legacy history and current-version dumps ([Legacy content dumps sunset](https://wikitech.wikimedia.org/wiki/Legacy_content_dumps_sunset)): they are offline from the 6th or 7th to the end of each month and stop after January 2027.
- The replacement exports (`dumps.wikimedia.org/other/mediawiki_content_history/jawikinews/` and `.../mediawiki_content_current/jawikinews/`) are empty for jawikinews.
- `pages-articles` is not affected by the sunset. It has only the latest revision of each page, so there is no first-revision date or contributor list. D4 therefore uses the article's own publication date, which the spec requires showing anyway.
- What the importer keeps, from 31,652 pages in the dump:

  | Result | Pages |
  |---|---|
  | Imported | 3,094 |
  | Not in the article namespace | 27,039 |
  | Stub, under 300 characters after cleaning | 646 |
  | Redirect | 495 |
  | Published before 2005-09-25 | 332 |
  | No publication status template | 31 (main pages, weather portals) |
  | No `{{日付}}` date | 13 |
  | Malformed markup after cleaning | 2 |

- A page counts as published if it carries 公開中, アーカイブ済 or 自動アーカイブ済, and as not published if it carries 査読中 or a similar template.

## D4. Wikinews (ja) licence

Date: 2026-12-17. Status: **Decided**. The licence is verified as far as public sources go; the owner decided the pre-2005 question.

Checked:
- The ja.wikinews footer, today: "2005年9月25日以降に投稿されたテキストは、一部の例外を除き、クリエイティブ・コモンズ 表示 4.0 (CC BY 4.0) で提供されます。"
- [Meta RfC: Update standard license for Wikinews](https://meta.wikimedia.org/wiki/Requests_for_comment/Update_standard_license_for_Wikinews) moved the Wikinews default from CC BY 2.5 to CC BY 4.0 in late 2024 to early 2025. Only de and ru stayed on 2.5. The exact switch date for ja was not found.
- The [Wikinews licence page on Meta](https://meta.wikimedia.org/wiki/Wikinews/License) gives 25 September 2005 as the date CC BY 2.5 was adopted across Wikinews. No source states the terms for ja text from before that date. The ja edition opened on 14 July 2005.

So SPEC.md was out of date: the current licence is CC BY 4.0, not 2.5.

Decision for M1:
- Store `Licence(code="CC-BY-4.0", allow_adapt=True, allow_share=True, share_alike=False)` on every imported article.
- Store the latest revision id and timestamp from the dump on every article. CC BY 2.5 and 4.0 have the same flags, so nothing the app does depends on when ja switched.
- Author credit: "ウィキニュースの寄稿者 (Wikinews contributors)", with a link to the page history (`asset_urls["history"]`), as usual for wiki content.
- Attribution line: `「<title>」, ウィキニュース (Wikinews, ja), <URL>, published <date>, by <author>, CC BY 4.0 (<licence URL>). Adapted for language learners.`
- Skip articles published before 2005-09-25, the edition's first 10 weeks (owner's decision, 2026-12-17). No source states their licence, and the spec rule is to skip items whose licence cannot be determined. 332 were skipped.
- "Published" means the `{{日付|…}}` date in the article, because the dump has no first-revision date (D3). For news articles this is the day the article was written.

## D5. JLPT word list

Date: 2026-12-17. Status: **Partly verified**.

- tanos.co.uk does not resolve (DNS failure, 2026-12-17). One mirror calls the original site "now defunct".
- Several mirrors state the licence the same way, for example [Bluskyo/JLPT_Vocabulary](https://github.com/Bluskyo/JLPT_Vocabulary): "Data from: https://www.tanos.co.uk/jlpt/ are licenced under Creative Commons "BY" by Jonathan Waller". No copy of the statement on the original site could be reached.
- Other mirrors ([elzup/jlpt-word-list](https://github.com/elzup/jlpt-word-list), [jamsinclair/open-anki-jlpt-decks](https://github.com/jamsinclair/open-anki-jlpt-decks)) carry an MIT licence for the repository, which does not settle the licence of the data.

Decision:
- The owner switched (2026-12-17) to Robin Pourtaud's [Kaggle dataset](https://www.kaggle.com/datasets/robinpourtaud/jlpt-words-by-level), CC BY-NC 4.0, saved as `data/jlpt/jlpt_vocab.csv`. The file is not committed for now (owner, 2026-12-17). The app is not commercial. It replaces the Bluskyo mirror described below. On 200 Wikinews articles: N3 coverage 91.4% against 89.5%, N1 words per article 5.1 against 6.5, unlisted words 23.9 against 21.9. It lacks some words the mirror had, such as けが and 読者; those go to the LLM check as unlisted.
- Credit "JLPT vocabulary by level by Robin Pourtaud (CC BY-NC 4.0), from Jonathan Waller, tanos.co.uk (CC BY)" in CREDITS.md and the How it was made screen.
- Mirror: [Bluskyo/JLPT_Vocabulary](https://github.com/Bluskyo/JLPT_Vocabulary) at commit `4358f932937ad0232194a36e9f4f875094910c6b`, files `data/vocab/parsedData/n{1..5}_vocab_cleaned.csv` (columns `Kanji,Reading`). It states the CC BY licence, parses the tanos files directly and documents its manual changes. Entries: N5 700, N4 649, N3 1,835, N2 1,846, N1 3,475.

Known limitation, found when grading real articles (M1):
- tanos "N1" is the old JLPT level 1, which also covers what is now N2. Common news words such as 報道, 予想, 公開, 体験, 達成 and 上昇 are listed as N1. Unadapted Wikinews articles grade at "about N1" with 72-81% coverage at N3.
- After reviewing M1 (2026-12-17) the owner asked for common words to be handled: a word rated N2 or N1 that is in the top 2,000 of JMdict's newspaper frequency bands (nf01-nf04) is graded N3, and the coverage threshold went from 95% to 85%. Of 14 words seen graded too hard, the rule covers 8 and reclassifies 419 of 3,475 N1 entries. School sources fit news worse: NINJAL's textbook list ranks 会見 and 決勝 near 10,000, and its school vocabulary database (CC BY 4.0) includes rare words. The owner does not want hand-written word levels, so the words the rule misses (such as 掲載 and 継ぐ) stay as listed. The N3 cap is a judgment call. To absorb misses, `lesson.hard_words` (3, owner asked for a limit of 2-5) allows that many distinct words two or more levels above the target. Revisit in M6, and for SCP in M4.
- The grader will therefore ask the simplifier to replace many of these words. The topic-word exemption (max 3) softens this. Thresholds are to be tuned with the evaluation set (SPEC section 6), and a better list is worth looking for before M6.
- A reading match also counts when the token and the entry share a kanji (上がる matches 上る/あがる at N4). Otherwise 上がる was graded N1 because only an N1 entry is spelt that way.

## D6. Hidden client-side retries

Date: 2026-12-17. Status: **Verified** in the SDK sources and docs.

- Gemini, `google-genai` Python SDK ([`_api_client.py`](https://github.com/googleapis/python-genai/blob/main/google/genai/_api_client.py)): with no `retry_options`, the sync client makes one attempt only. The async aiohttp path still makes one hidden retry on connection errors. When `HttpRetryOptions` is given, `attempts` is the total number of attempts, including the first (default 5).
- Anthropic Python SDK: `max_retries` defaults to 2, retrying 408, 409, 429, 5xx and connection errors.

Decision: build the Gemini client with `HttpOptions(retry_options=HttpRetryOptions(attempts=1))`, which also turns off the aiohttp retry, and the Anthropic client with `max_retries=0`. Every retry is ours and is written to `llm_calls`.

## D7. Sampling parameters

Date: 2026-12-17. Status: **Verified** in Anthropic's current API reference.

- Claude Haiku 5.5 returns a 400 for non-default `temperature`, `top_p` or `top_k`. From API version `2026-10-21`, sending any of them returns a 400 on every Claude model.
- Claude Haiku 5.5 also rejects assistant prefill. Thinking is on by default with effort `medium`.

Decision:
- `llm/factory.py` sends no sampling parameters to either provider.
- Claude structured output uses `output_config.format` through `client.messages.parse()`, not prefill or forced tool use.
- Effort is set explicitly in config per role, not left to the default.

## D8. Telling Gemini per-minute and per-day 429s apart

Date: 2026-12-17. Status: **Open**, to settle during M1.

The docs found do not show how a 429 `RESOURCE_EXHAUSTED` from the free tier says which quota was hit. Google APIs normally put a `QuotaFailure` detail with a quota id containing `PerMinute` or `PerDay`, but this was not confirmed for the Gemini API.

Plan:
- Every 429 body is logged as a warning (`Gemini 429 body: …`) and stored in `llm_calls.error` (first 4,000 characters): `SELECT created_at, model, error FROM llm_calls WHERE outcome LIKE 'rate_limited%'`.
- When the first real one appears, check `classify_gemini_429` against it, save the redacted body as a test fixture and close this entry.
- Until then, the local counter is the main daily guard. A 429 that still fails after 3 per-minute retries is treated as a daily limit and pauses the run. This errs towards pausing.

## D9. Python 3.15 and uv

Date: 2026-12-17. Status: decided by the owner (relayed from another working session); dependency check **Verified** for M1.

- The backend uses Python 3.15.2 (the installed system Python) instead of the 3.12 in the original spec, and uv 0.13.7 for environments and locking.
- Check: on macOS arm64, `uv pip install --only-binary :all:` into a fresh 3.15 venv installed every M1 dependency from wheels, with no source builds. All imports worked, and SudachiPy tokenised a test sentence.
- Resolved versions: sudachipy 0.7.0, sudachidict-core 20261015, langgraph 1.3.4, langgraph-checkpoint-sqlite 3.2.0, langfuse 5.3.0, google-genai 3.11.1, anthropic 2.22.0, pydantic 2.14.4, fastapi, typer, lxml 6.2.1, mwparserfromhell 0.7.3.
- M2 and M3 dependencies also have 3.15 wheels, for Linux amd64 and arm64 too (checked in M3a). If a new one has none, tell the owner rather than fall back to 3.12.
- Two packages are a major version past what common examples show: anthropic 2.x and langfuse 5.x. Step 0 of M1 checks their current docs before any code is written against them.
- SudachiPy 0.7 deprecates `Dictionary.create()` in favour of `Dictionary.tokenizer()`.

## D10. Implementation choices in M1

Date: 2026-12-17. Status: decided during M1.

- **Synchronous code.** `SourceAdapter`, the graph and the LLM clients are synchronous. Requests run one at a time anyway (budget, per-minute limits), and sync code keeps the checkpointer and SQLite simple. SPEC section 4 now shows the sync interface. FastAPI in M3 can run a generation in a worker thread.
- **Graph state is plain JSON.** Dicts and lists, not Pydantic objects, so checkpoints serialise without registering types and survive code changes. The Pydantic models validate at the node boundaries.
- **Checkpoints** go in `data/checkpoints.sqlite`, separate from `data/digest.sqlite`. A run that pauses on quota, or fails on an LLM error, resumes with `digest run --resume <run id>` and does not repeat finished nodes. This is already tested here, ahead of M2's acceptance item.
- **One generation at a time.** An OS file lock on `data/run.lock` is released automatically if the process dies.
- **Per-minute limits are applied locally too.** Before sending, the budget counts that model's requests in the last 61 seconds and waits if needed, so the provider's 429 is rarely reached.
- **Transient errors** (5xx, timeouts) are retried twice, after 45 and 90 seconds (owner, 2026-12-17). Every attempt counts against the daily cap, so fewer retries. Gemini returned 503 "high demand" in bursts on 2026-12-17; a 5, 10, 15 s schedule was too short. Per-minute 429s still get 3 retries, counted separately.
- **Repair cap.** At most 2 repair attempts per run across both roles (`llm.max_repairs_per_run`). A repair re-sends the request with the invalid answer and the validation errors. Validators also reject answers that break rules the schema cannot express: an unknown candidate id, a grammar phrase that is not in the draft, more than 3 topic words.
- **"Harder than requested"** is set only when the published draft still has vocabulary or grammar problems. A draft that fails only on length gets `length_off_target` instead.
- **Langfuse 5.x.** One root span `daily-lesson` per run invocation, with `propagate_attributes` for tags and `session_id = run_id`, so a resumed run's traces are grouped. Node spans are given the trace id and root span id explicitly. Without keys, a no-op tracer is used and the Langfuse client is never created.

## D11. Self-hosted Langfuse

Date: 2026-12-17. Status: decided by the owner (base URL set to `localhost:3100`); port 3100 confirmed by the owner; compose file and image versions **VERIFY** before M3.

- Langfuse runs locally instead of Cloud. The code needs no change: `config.py` already reads `LANGFUSE_BASE_URL`. Cloud stays possible by pointing it at `https://cloud.langfuse.com`.
- Nothing listens on 3100 until a Compose service maps `3100:3000` for `langfuse-web`. Langfuse v3 also needs a worker, Postgres, ClickHouse, Redis and MinIO. Put them behind the `langfuse` Compose profile so the base `docker compose up` stays small.
- Keys from Cloud do not work locally. Create an org and project in the local UI and copy the new keys into `.env`.
- Change the default secrets (`NEXTAUTH_SECRET`, `SALT`, `ENCRYPTION_KEY`, database passwords) and bind every published port to `127.0.0.1`. Take the compose file and versions from the current official Langfuse self-hosting docs, not from memory.
- Traces then stay on the owner's machine, which also removes Langfuse Cloud from the privacy notes. The Gemini free-tier notice is unchanged.

## Not needed for M1

These remain **VERIFY** in SPEC.md and will be checked before the milestone that uses them:

| Item | Milestone |
|---|---|
| VOICEVOX character terms | M2 (speech), done: D22 |
| scp-jp.wikidot.com robots.txt and terms | M4b, done: D30 |
| tadoku.org terms for linking PDFs and MP3s | M4a, done: D29 |

## D12. Anthropic removed

Date: 2026-12-17. Status: decided by the owner. Other providers are allowed again since D31.

- The app runs on the Gemini free tier only. The `anthropic` provider, `ANTHROPIC_API_KEY`, `claude-haiku-5-5` limits, `anthropic_effort` and the `anthropic` dependency are gone. D6 and D7 remain correct for Gemini; their Claude parts are historical.
- `llm/factory.py` is still the single place for provider code, so a provider can be added back there.
- SPEC.md no longer mentions Claude as an option. The README comparison in M6 is Gemini 3.8 Flash against Gemini 3.5 Flash-Lite.

## D13. JMdict licence and source

Date: 2026-12-17. Status: **Verified** on EDRDG's pages.

- [EDRDG licence statement](https://www.edrdg.org/edrdg/licence.html): the dictionary files, and files derived from them, are CC BY-SA 4.0. Commercial use is allowed, and software using them need not be open source.
- An app must acknowledge the source in its documentation and on an About/Sources screen (a start page is not enough), link to the licence, and have "a procedure for regular updating" of the data.
- Non-English glosses have separate copyright holders. Use English only.
- Download: <https://www.edrdg.org/pub/Nihongo/JMdict_e.gz>, regenerated daily. The page gives no checksum. (`ftp.edrdg.org` failed the certificate check on 2026-12-17.)
- Already used by the grader for common words (D5). `digest wordlist fetch --refresh` updates it.
- Update, 2026-12-18 (owner asked that lookups read only what they need): parsing the whole file took about 1.4 s, twice per run (common words, glossary meanings). It is now parsed once into an SQLite index, `data/downloads/jmdict/jmdict.sqlite` (about 56 MB, 3 s to build), at `digest wordlist fetch` or on first use. It is rebuilt when the download's size or time changes, or when `INDEX_VERSION` in `grading/common.py` is bumped. Loading the word list takes 0.04 s after that. On the real file the index gives the same common words and the same meanings for 3,000 sampled words as the full parse did.
- Alternative: [jmdict-simplified](https://github.com/scriptin/jmdict-simplified) offers the same data as JSON, CC BY-SA 4.0, released weekly. Its releases can be pinned by tag.

For M2:
- Fetch with a script into `data/downloads/`, not committed, with a command to refresh it. JSON or XML is the implementer's choice.
- The code licence (D15) covers the code only. Exported samples containing JMdict glosses are CC BY-SA 4.0, including samples from CC BY Wikinews text.

## D14. Kanji and sentence-length checks in the grader

Date: 2026-12-17. Status: approved by the owner, implemented as warnings.

SPEC section 5 says the code stage checks kanji and sentence length, but section 6 has no pass condition for either.

Decision: add both to `GradeReport` as warnings that fail nothing and are not fed back to the simplifier. Tune with the M6 eval set, then decide whether either becomes a pass condition.

- Sentence length: flag sentences over 50 (N4), 70 (N3), 90 (N2) characters, not counting whitespace and punctuation. These numbers are guesses, not from a source.
- Kanji: flag distinct kanji two or more levels above target, outside proper nouns, SCP terms and topic words. A kanji's level is the easiest level of any word in the vocabulary list that is written with it, so no second list is needed. This is rough.

## D15. Code licence

Date: 2026-12-17. Status: decided by the owner.

PolyForm Noncommercial 1.0.0 in `LICENSE`, replacing the MIT planned in SPEC. Others may use, change and share the code for non-commercial purposes only. It does not cover data or lesson content.

## D16. Word list export, optional rating, coach feedback

Date: 2026-12-17. Status: decided by the owner.

- No spaced review in the app. Unknown words are saved and exported as CSV (`word`, `reading`, `meaning`) for Anki or another app.
- The "too easy / right / too hard" rating stays, but is optional. It is data for development (evaluation and quality), stored locally and sent to Langfuse as a score. It does not change the level, which is set in Settings. The screen says so.
- The translation coach is called "coach feedback" everywhere (`coach_feedback` table and endpoint), not "review".

## D17. Words without a JLPT level

Date: 2026-12-17. Status: decided by the owner, implemented.

The LLM check failed a draft for a single unlisted word it found hard, and rejected its own whole answer if it named a word that was not on the list we sent. Many ordinary words (サッカー, 野球, 容疑者) have no JLPT level, so this cost drafts and repairs for nothing.

- The code stage fails a draft when more than 15% of its distinct content words have no JLPT level (`max_unlisted_share` in `config.yaml`, compared as a whole percentage). Each word counts once by dictionary form, as for stretch and hard words. The words are sent back to the simplifier.
- Not counted: proper nouns, katakana words Sudachi does not know (mostly foreign names), and declared topic words with the words they are made of (臨床心理学者 covers 臨床). The last group is also left out of the list the LLM judges.
- Unlisted words the LLM finds hard are warnings. Words it names that were not on the list are ignored.
- Entries written with a tilde (～回, 各～) used to be dropped, so 時, 回 and 側 counted as unlisted. They now have their listed level when the word is attached to another one, and only if it has no level of its own.

The first version counted every occurrence. In an article about an arrest, 容疑者 appeared 12 times and made up almost half of the 28% unlisted. Counting each word once gives higher percentages in most texts, so the same 10% is stricter: on the 23 drafts stored so far the share is 2.3%-18.8% and 8 are over the limit, against 4 before. Of 400 source articles, 99% are over. Tune with the M6 eval set.

Update, same day: the owner raised the limit from 10% to 15%. The figures above were measured at 10%.

## D18. Short articles are not shortened

Date: 2026-12-17. Status: decided by the owner, implemented.

A 413-character article adapted to N3 came back at 58% with its last paragraph missing. The prompt asked for 70-85% by removing detail, which makes no sense for a text this short: the owner can read 400-500 characters.

Originals of up to 600 characters (`full_length_chars` in `config.yaml`) are simplified but keep their length: 90-110% at every level below N1, with the usual 5 points of tolerance. That is 1,783 of the 3,094 imported articles. (The limit was 500 at first; the owner raised it to 600 the same day.) The simplifier prompt (version 2) says to keep every paragraph and detail in that case.

Update, same day: longer articles came back too short as well. Over 7 runs, 5 first drafts had 51-59% of the source against the 70-85% asked for, so length used up most retries. The range stays (but see D23: length no longer fails a draft). The prompt (version 4) asks for a sentence-by-sentence rewrite instead of "shorten by removing detail" and gives the number of source sentences, and the feedback gives characters to add instead of a percentage.

## D19. Names and feedback on unlisted words

Date: 2026-12-17. Status: decided by the owner, implemented.

A draft with 13% unlisted words was sent back with a list of 14 words and "Replace some of". Replacing 4 was enough, but the model replaced nearly all of them: 厚生労働省 became 国の役所 and 新型インフルエンザ became 新型の病気.

- The feedback says how many words to replace, and to keep names and the words the story is about. The number is enough whichever words the model picks.
- The simplifier prompt (version 3) forbids replacing names with general words.
- Not adopted: recognising ministries, laws and events by their capitalised English name in JMdict. It also caught ordinary words (立ち入り禁止, "Keep Out"), and the owner prefers missing a name to skipping a real word. Ministries therefore still count as unlisted, because Sudachi tags them as ordinary nouns.
- Not adopted: counting the top 2,000 newspaper words without a JLPT level as N3. Of the top 1,000, 150 have no level, and many of those are hard (喚問, 暫定, 派閥, 喪主).

## D20. More stretch words

Date: 2026-12-17. Status: decided by the owner.

`stretch_words` goes from 5 to 10: a lesson may have up to 10 distinct words from the next level up.

## D21. Fidelity checker, translator and saved lessons

Date: 2026-12-18. Status: decided during M2.

**Which drafts are fidelity-checked.** Each draft is checked at most once:
1. A draft that passes the grader is checked right away. If it fails and fewer than 3 drafts exist, it goes back to the simplifier with the quoted problems.
2. After the third draft, the drafts not yet checked are checked from the easiest, until one passes.
3. If every draft fails, the run ends without a lesson and cannot be resumed. The article is marked failed, so the next `digest run` picks another one.

This needs at most 3 fidelity requests, as in the SPEC budget table. Since D24, a draft that failed the fact guardrail is never fidelity-checked or published.

**Numbers are also checked in code** (`grading/numbers.py`). Superseded by D24: the model no longer judges the numbers the code finds. Test at the time: a real draft with 28億8000万 changed to 38億8000万 was caught by the code and by Flash-Lite, with quotes (2026-12-18).

**Other fidelity problems** come from the model with quotes from both texts. Quotes are not checked against the texts, and every reported problem fails the draft. False alarms are measured with the M6 fidelity set.

**Translator.** One call: an English sentence per Japanese sentence (validated by number), glossary meanings in context, 2-4 grammar notes. Grammar notes that do not match the text are dropped rather than repaired. The lite role's output limit went from 4096 to 8192 tokens, since dev mode runs the translator on it.

**Glossary.** Words above the target level, topic words, and up to 15 words without a JLPT level (`glossary_max_unlisted`), in text order. At N1, the N1 words. Meanings come from the translator; JMdict fills gaps, and a lesson that uses it shows the JMdict credit, because that makes it CC BY-SA. Update, 2026-12-18 (owner): a word was dropped when neither had a meaning, mostly compounds kept as topic words. Now JMdict is also asked for its parts (容疑者 as 容疑 (suspicion) + 者 (person)), used only when every part has a meaning; failing that, the word stays in the glossary with its reading and level and no meaning. JMdict gives up to 3 meanings per word, from the entries with the word's reading.

**Saved lessons.** One row per lesson in the `lessons` table, keyed by run id. `digest show` falls back to `runs.result` for M1 runs. An English translation counts as an adaptation for the attribution line, so N1 lessons say "Adapted for language learners" too.

## D22. VOICEVOX

Date: 2026-12-18. Status: **Verified** for the general terms and 剣崎雌雄; voice chosen by the owner.

- Engine: `voicevox/voicevox_engine:cpu-0.26.2` (latest release, 2026-11-14), pinned in `docker-compose.yml`, published on `127.0.0.1:50021`. It has an arm64 image (about 2.1 GB).
- [VOICEVOX terms](https://voicevox.hiroshiba.jp/term/): commercial and non-commercial use is free, and a credit showing VOICEVOX was used is required. Audio is subject to each voice's own terms.
- [ずんだもん and 四国めたん guideline](https://zunko.jp/con_ongen_kiyaku.html) (SSS LLC): commercial and non-commercial use with the credit `VOICEVOX:ずんだもん`, visible to a user who looks for it, for apps on an about or credits screen. It forbids political or religious use, among other things. The owner judged that reading news aloud for personal study is a voice assistant use, not political use (2026-12-17).
- Voice: 剣崎雌雄, style 21 (ノーマル, its only style), set in `config.yaml` (`speech.speaker`). The credit is read from `/speakers` for the configured style, so it follows a change of voice. Update, 2026-12-18: the owner found ずんだもん too childish and switched from it (style 3).
- 剣崎雌雄 terms: the engine's speaker policy says audio made with it can be used commercially and non-commercially with the credit `VOICEVOX:剣崎雌雄`, and links the [character terms](https://frontier.creatia.cc/fanclubs/413/posts/4507) (fan club 銃口會, 2022-06-30). The public part of that post puts basically no limits on fan works and asks for care with anything that could trouble living real people; the rest of the post is members only and was not read. The public part has no political or religious ban like the ずんだもん guideline. News lessons name real people, but only read the source text aloud.
- The terms of 青山龍星, No.7 and 春日部つむぎ could not be read (their links are rendered by script). Check them before switching.
- Reading check: Sudachi's reading is compared with the engine's moras after normalising particles (は, へ, を) and long vowels; numbers and Latin text are not compared. On 85 sentences of the M1 drafts, 13 were flagged, and each was a real difference: the engine was wrong for 譲渡 (ゆずりわたし) and 後 (ご); Sudachi was wrong for 局 (つぼね), 西湖 (にし こ) and some names. So the furigana are wrong in some flagged sentences too. Fixes go in `data/readings.yaml` (engine only, as the spec says); the furigana side is not fixable yet.
- Sudachi reads numbers in digits one digit at a time (28億 as にはちおく), so numbers written in digits get no furigana. 日 and 人 after a number get their counter reading (ついたち, ふつか, ふたり). Update, 2026-12-18: kanji numbers before 日 and 人 got the plain reading of the number (二日 as ふた + か, 四人 as よん + にん). Both now come from one table: a kanji number always gets the reading for its counter (ふつ + か, よ + にん, じゅうしち + にち), and a number in digits gets one only where the counter changes it (3日 as みっ + か). Other counters (本, 匹, 分) still use Sudachi's readings.

## D23. Length does not fail a draft

Date: 2026-12-18. Status: decided by the owner.

The owner wants long, complex articles simplified properly, and the length target got in the way: in M1, most retries went on length alone, and in the first M2 run all three drafts were "too short" while passing every level check.

- A draft is no longer sent back for length. Length outside the range (with the ±5% tolerance) gives a note in the progress output and the `length_off_target` label on the lesson.
- When a draft goes back for a level or fidelity problem, the length note goes with it as "If you can without making the text harder: ...".
- The simplifier prompt (version 5) calls the length range a guide, with easy Japanese and the main facts first.
- Losing a main fact is still caught: the fidelity checker reports omissions.
- The length bands (SPEC section 3 and D18) are unchanged, as the target the simplifier is given.

## D24. Fact guardrail in code; fidelity check by the model only

Date: 2026-12-18. Status: decided by the owner, implemented.

The fidelity check asked the model about numbers the code could not find in the source, and accepted a number if the model quoted any source phrase, even one with another amount: a draft with 25日 passed with the quote 二十三日. The owner decided that the model judges meaning only, and that numbers and names are checked in code, which the model cannot overrule.

- A `guardrail` node runs after every draft, before the grader (`grading/facts.py`). A draft fails if it has a number whose value is not in the source or title, or a name (Sudachi proper noun, or katakana word Sudachi does not know) that is not in the source or title. The problems go back to the simplifier with the grader's.
- Numbers in the draft are what Sudachi tags as numerals, so 四月 and 五人 are checked and 一部, 千葉 or 八百屋 are not. Allowed as before: other spellings, era years, 15時 for 午後3時, the publication year, month and day; new: the month before (and the year before in January), for an event just before publication.
- A draft that fails the guardrail is never fidelity-checked or published. If no draft passes both, the run ends without a lesson and the article is marked failed, as in D21.
- Proportions are compared as amounts: 1%, 百分の一 and 0.01 are the same, 3割 is 30%, and 半数 or 半分 in the source is 50%, within half a percentage point (so 33% matches 3分の1). 過半数 is not a half. A word in the draft (半分) is not checked as a number.
- Topic words are not a fact check. A declared topic word the source does not use is graded like any other word, with a warning, instead of failing the draft (`grading/rules.py`).
- The fidelity prompt (version 2) no longer has a numbers section. The simplifier prompt (version 7) says that numbers and names are checked against the source, and how to write a proportion.

**Measured on real drafts** (2026-12-18). The local database had been reset, so the drafts came from the local Langfuse traces: 25 drafts from 10 runs, each checked against its source part.
- Numbers: 3 real errors, a wrong year (二〇〇一年 for 2007年), a wrong count (1万717人 for 1717人) and a broken year (二〇年 for 2000年). The first two are from M1 runs, which had no fidelity check, so they were published. One false alarm, 百分の一 for 1%, in two drafts; one of them was the published draft. The proportion rule above fixes it, and the guardrail now flags exactly the 3 errors.
- Names: no flags. The worry that the simplifier adds 日本 or writes アメリカ for 米 did not show; the check stays and is measured again with the M6 fidelity set.
- Topic words: one flag, 訴え declared while the source says 訴訟 and 提訴. Not a fact error, which is why topic words moved to the grader.

Update, 2026-12-18 (owner), from two drafts of real runs:
- A number that mixes two ways of writing fails the draft: 二〇〇十八 (it was read as 2008 and passed) or 二〇0七. Pairs of neighbours such as 二三十 (twenty or thirty) are allowed, and so is a number the source writes the same way. None of the 3,094 stored articles has such a number.
- Sudachi takes some numbers for names (月三 and 千 in 月三千), which failed a draft as unknown names. Proper nouns made of number and date characters only are now checked as numbers. Other words wrongly taken for names stay a known limit.
- Dates of relative words are worked out in code (`grading/dates.py`): 昨年, 来月, 昨日 and similar, from the publication date. 313 of the stored articles use one that needs a calculation, and the guardrail used to reject the correct date (昨年 to 2009年). The simplifier (version 8) and fidelity (version 3) prompts list the dates, so the model copies them. The guardrail accepts a value only before its own 年, 月 or 日: 昨日 allows 20日, not 20人.
- Not resolved: 今日 (also "nowadays"), 先週 and 来週 (no exact date), fiscal years (来年度), and words that count from a date in the text (前日, 翌年). The simplifier is told to keep 先週, 来週, 前日, 翌日, 前年 and 翌年.

## D25. UI built in two passes

Date: 2026-12-18. Status: decided by the owner.

The spec listed screens and functional UI requirements but no visual design or UX, and M3 asked for an "attractive" portfolio screen without saying what that means.

- M3 builds a functional app: every screen and flow works, with browser defaults and minimal CSS (SPEC section 10, "Two UI passes").
- A new M6, "Design and UX", follows M5. Evaluation and release moves to M7, so the README screen recording shows the finished UI. In entries before this one, "M6" means what is now M7.
- After M5 rather than after M4, because M5 adds three UI flows (coach feedback, saved words, rating) that would otherwise be designed separately.
- The owner drafts mockups outside the repo before M6 (prompt in `docs/design/mockup-prompt.md`). The chosen direction goes here, with screenshots, before building.

## D26. API server (M3a)

Date: 2026-12-18. Status: decided during M3a, updated after the owner's review the same day.

- **Runs are on a background thread**, one at a time, with the same file lock as the CLI. A run still marked "running" while no process holds the lock is reported as "interrupted" and can be resumed.
- **The scheduler is off by default** (owner, `app.schedule: false`). Lessons are started by hand. When on, it behaves as in SPEC section 10 "Scheduling".
- **Failed runs are never retried automatically.** In M1-M2, failures were outages or articles with no faithful draft, and retrying would use up the day's requests. A new start also skips an article that was given up on.
- **Several lessons a day are allowed** (owner).
- **Level and voice are chosen in Settings** and stored in the database; `config.yaml` holds the defaults. Only 剣崎雌雄 and ずんだもん have had their terms checked (D22): check any other voice before publishing samples made with it.
- **Audio of a saved lesson is made again as a whole**, because one voice credit covers the lesson.
- **First start downloads the Wikinews dump and JMdict** (`app.auto_download`). The word list is downloaded by hand.

## D27. Design direction: A, Paper

Date: 2026-12-18. Status: direction chosen by the owner. Corrections follow from the spec and the code, and were reviewed by the owner the same day.

The handoff is `docs/design/HANDOFF.md`, with prototype sources in `docs/design/prototype/` and screenshots in `docs/design/screenshots/`. The prototype's runtime was not in the export, so the screenshots come from a small script that expands the templates; details may differ slightly from the canvas. The sample article is invented, not a real Wikinews text.

**Corrections: the handoff does not match the app**
- Wikinews is CC BY 4.0 (D4), not 2.5. The mistake came from our mockup prompt, now fixed. Show `attribution` from the API, never a fixed text. The same goes for the voice credit, which follows the chosen voice (D26).
- How it was made: Split and Fact check are code, with no model (D24). Level check is code, then Flash-Lite for grammar. Fidelity check uses the main model, so "the main model is kept for writing" is wrong. Fill the table from `llm_calls`.
- Every draft gets both the fact check and the level check, so a draft can fail both. Tabs and progress rows need room for two verdicts.
- Today has no state for "no lesson yet". Lessons are started by hand by default (D26), so it needs a "Make today's lesson" button, and a way to make another one. "A new lesson arrives tomorrow" is wrong.
- Paused: with the scheduler off nothing continues at 09:00 by itself. It needs a Resume button, enabled after `resets_at`. The time comes from the API. An `interrupted` run also needs Resume.
- Failed: also covers outages and other errors, not only drafts with wrong facts. Show `error`.
- Also missing: no LLM key, VOICEVOX still down after "Generate audio", a failed coach request, empty Library and Words, and the `length_off_target` label.
- First start also downloads the Wikinews dump. The word list never downloads by itself, so it is "Missing", not "Waiting". Its path is `data/jlpt/jlpt_vocab.csv` and the link is `word_list_url`.
- Words CSV has three columns and no source sentence, so that no article text is exported (SPEC section 9).
- Original text is offered from N3 up only (SPEC section 3).

**Corrections: layout and interaction**
- The word card sits below the whole text, so in a real lesson it opens off screen. Use a small card over the word instead: hovering shows it, and a click or Enter keeps it open so that "Save word" can be reached. Escape closes it.
- The dotted underline is a border on a tall line, so it sits nearer the next line's furigana than its own word. Use `text-decoration` with an offset.
- Translate: feedback needs every reference revealed first, and "Next: Rate" appears only after feedback. Allow feedback on any sentences the learner has filled in, and always show Next.
- The white switch knob on the dark accent has a contrast of 1.8:1. Use `onAccent`. The other text and control pairs checked pass WCAG AA.
- Serve the fonts from the app, not from Google Fonts, so it works offline and makes no outside requests.

**Needs backend work**
- M3b: a meaning for tapped words that are not in the glossary. SPEC section 9 says JMdict, but the API returns only the reading and level.
- Not available, left out unless asked for: times for steps without an LLM call, download percentages, progress while audio is made, "Play a sample".

**Decided by the owner**
- **No phone layout for now.** It moves from M6 to "Later". Known problems in the phone mockups, for when it is picked up: the player and navigation cover a third of a 360 x 740 screen in Read, the step tabs are cut off at "4 Rate", and in How it was made the loop bracket ends up under Audio and the requests table scrolls sideways.
- **No scheduling for now.** Today needs the "Make today's lesson" button, and Resume for paused and interrupted runs. The scheduler code stays, turned off (D26).
- **Title:** the original Japanese title. An English translation can be added as something the learner opens, which needs a title field in the translator's output. M3b shows the Japanese title only.
- **How it was made shows only data that exists.** Each draft lists the problems the next draft no longer has, worked out from the reports. Original and final are side by side without highlights.

**Lesson progress in Library** (decided by the owner)

Nothing recorded what the learner has done: the existing statuses are about runs and articles.
- Three states: New (never opened), Started, Done. Done is set by a "Finish lesson" button, not guessed from the steps visited, since steps can be skipped.
- The last step is stored too, so a lesson reopens where the learner left it.
- Failed runs stay out of Library, because there is no lesson to open. Today shows them.
- A new `lesson_progress` table (lesson id, last step, started, finished), one endpoint to update it, and a status field in the lesson list.
- Built in M5, with the rest of the learning loop.

## D28. Choices in M3b

Date: 2026-12-18. Status: decided with the owner before M3b, or during it.

- **Langfuse is not in Compose.** It replaces the `langfuse` profile planned in D11. The app takes the address and keys of any server from `.env`. Inside the container `localhost` is not the host, so traces are sent to `LANGFUSE_DOCKER_URL`, while links in the browser keep `LANGFUSE_BASE_URL`.
- **No CLI or `digest serve` on the host while the stack is up.** The file lock does not hold between a container and the host (checked on Docker Desktop for Mac), and SQLite's WAL mode needs every process on the same machine. Use `docker compose exec backend digest ...`.
- **TypeScript 6, not 7**, because `typescript-eslint` 8.76 does not support 7. Move once it does.
- **pnpm instead of npm**: no undeclared imports, install scripts blocked, and versions published less than 24 hours ago rejected. The last one can fail an install right after a release.
- **Unfinished lessons are in Library** (owner, changes D27). The quota resets at midnight Pacific time, so in Europe a run usually pauses on one day and can only continue on the next, when Today no longer shows it. Paused and interrupted runs can be resumed from there. Failed runs are hidden after 2 days but kept; after a temporary failure they can be tried again, unless the article was given up on.
- **A resumed run moves to the day it is resumed** (owner) and becomes that day's lesson. The scheduler resumes it instead of starting another.
- **Translations typed in Translate stay in the browser** (`localStorage`) until M5 stores them with the coach feedback.

## D29. Tadoku books (M4a)

Date: 2026-12-18. Status: site terms **Verified**; the rest decided during M4a. The split of M4 into M4a (Tadoku) and M4b (SCP and rotation) is the owner's.

- [robots.txt](https://tadoku.org/robots.txt) only disallows `/wp/wp-admin/` for generic agents.
- [How to use the free books](https://tadoku.org/japanese/en/free-books-en/note-en/): use them under CC BY-NC-ND 4.0, do not change them or add translations, explanations or tests. Links are allowed with credit to NPO多言語多読.
- **No hand-picked catalogue** (owner: keeping a YAML file up to date is tedious). The app reads the one page that lists all free books, and stores the list for 30 days, or one day when every book has been read. To open a book it reads that book's page only. That is at most four requests for a normal lesson, 2 seconds apart, so it is not a crawl.
- On 2026-12-18 the list had 143 books. From level 2 up, 43 of them have narration: 14 at level 2, 20 at level 3, 8 at level 4 and 1 at level 5.
- **Lessons start at level 2** (owner, since the app is for N4 to N1), easiest first. Tadoku's [level page](https://tadoku.org/japanese/levels/) gives JLPT levels: 1 is N5, 2 is N4, 3 is N3, 4 is N3-N2, 5 is N2-N1. The books are written for those levels, so they need no simplifier, curator or shortening. The choice does not follow the level in Settings: an exception among the sources, confirmed by the owner.
- **There is no API for the books** (checked 2026-12-18). The site's WordPress API has no book type (`/wp/v2/book/<id>` is a 404) and lists no media for a book. The [book search](https://tadoku.org/japanese/book-search/) can filter by level and narration, but it is also a web page and does not show the licence. The app already uses the site's book numbers, as ids and in the address of a book's page.
- **No "How it was made" link for books** (owner): no model is used.
- The licence notice is checked twice, in the list and on the book's page, and a book without credits is skipped.
- **If the page layout changes**, the stored list is still used, and a run whose book pages cannot be understood fails with a message that says so. An entry of the list that cannot be read is left out, and a list without any narrated book is not stored. An unusable book is skipped for good, unless three in a row are unusable: that looks like a new layout, so none of them is ruled out.
- **The files are downloaded, not linked**, so a lesson works offline and the site gets one request per file. They stay in `data/downloads/`, which is not in Git, and the app serves them byte for byte. A deleted file is downloaded again when its lesson is opened, from the address stored in `articles.asset_urls`.
- **A path of its own in the graph** (`pick_book` -> `package`), chosen by source at the start. No step that reads or changes text can be reached from it, and a test walks the graph to prove it. `route_after_split` still sends any other text whose licence forbids changes straight to `finalize`.
- **No LLM key, word data or VOICEVOX needed**, so a book can be opened before the setup is complete. A book run also resumes after the LLM mode has changed.
- A lesson has `book` set, no target level, and no text or sentences, so there is nothing in it for a word list or an export. The app has no export yet: M5 tests that part with the CSV.
- A book whose file is gone (404 or 410) is marked failed and skipped. After any other download error the run can be tried again.

## D30. SCP texts come from a dataset, not from Wikidot

Date: 2026-12-18. Status: terms and dataset **Verified**; decided by the owner. Built in M4b.

- [robots.txt](https://scp-jp.wikidot.com/robots.txt) allows the pages, but the [Wikidot terms](https://www.wikidot.com/legal:terms-of-service) prohibit "any automated use of the Services that is not officially available", including reading, except RSS feeds. A hand-picked URL list would not help, since the app would still fetch the pages.
- Source: [TeamDelta/scp-wiki-jp](https://huggingface.co/datasets/TeamDelta/scp-wiki-jp), revision `88f05bf854018e4d4e1e7a451aa3dd53949cbed2`, a snapshot of 28,935 scp-jp pages from 2026-11-24, about 200 MB of Parquet. It has the URL, title, author, tags, wikitext and plain text of each page.
- Licence: the [licensing guide](https://scp-jp.wikidot.com/licensing-guide) says CC BY-SA 3.0, with listed exceptions. The dataset is CC BY-SA 4.0, a later version that 3.0 allows for adaptations, so lessons are 4.0 too.
- Counts, for pages tagged `jp` with no translation credit: 2,853 Tales (423 of 300 to 1,500 characters) and 3,833 SCP articles (281 of that length). All have an author.
- **Both Tales and SCP articles are used, the shortest first** (owner). **Redactions (█) stay** (owner): 2,913 of the articles and 757 of the Tales have them, and they belong to the style.
- Translated works are left out (owner: original Japanese only). Most have no credit for the original author in the page source.
- For the importer: the `text` column of some pages includes script code, credit boxes and rating widgets. None of the short Tales has a tag for sexual content or self-harm, so `content.exclude` needs a check of the full text.
- Rejected: [yuiseki/scp-jp-plain](https://huggingface.co/datasets/yuiseki/scp-jp-plain). It has only SCP-001-JP to SCP-999-JP and no author column.
- Pasted text (SPEC 4.4) had no milestone and is now in M5 (owner).
- The curator picks from the shortest unused works and checks their full text for excluded content. A keyword list would miss things.
- The importer reads the wikitext: the `text` column keeps credit boxes and template variables.
- Skipped: works under 300 characters, artwork and manga (the pictures carry the story), jokes (owner: short, with broken or playful Japanese), and pages whose markup cannot be turned into text, such as `ListPages` page offsets.
- `pyarrow` reads the Parquet files (owner).
- The curator also rejects unreadable texts, such as lyrics or ciphers. Otherwise they would stay among the shortest candidates and crowd out the rest. The reason is narrow and needs a quote as evidence: with a broader one, Flash-Lite rejected nearly every story it did not pick.
- What the curator rejects is kept as a content tag, not as a failed item, so that stories come back when the learner allows that content.
- Stories have their own curator and simplifier prompts. The fidelity prompt is shared, with a few rules added for stories only (owner). What is sent for news is unchanged, so its baselines still hold. Words such as 昨年 stay as they are: in fiction they do not count from the publication date.
- The wiki's terms (`data/scp_terms.yaml`) have an English name, which the translator uses.

## D31. Code cleanup and evals come next, and other LLM providers are allowed

Date: 2026-12-18. Status: decided by the owner. The working plan in SPEC section 13 is a draft until the owner has reviewed it.

- A new M5, "Code cleanup and evals", is done before M4b. M4b stays open and unchanged, for later.
- The later milestones move by one: the learning loop is M6, design and UX M7, evaluation and release M8. In D25 to D30, "M5", "M6" and "M7" mean what are now M6, M7 and M8. In entries before D25, "M6" means what is now M8.
- Why now: the simplifier prompt is at version 8 and the fidelity prompt at version 3, with no repeatable measurement. SCP texts (M4b) and the coach prompt (M6) will need a baseline to compare with.
- The fidelity set moves here from the release milestone, and a simplifier set is added. The level and end-to-end sets stay in M8.
- **Other providers are allowed** (owner). Anthropic was removed only for development (D12). Gemini stays the default, provider code stays in `llm/factory.py`, and the app never switches provider or model by itself.

## D32. Evaluation: own runner, no LLM judge

Date: 2026-12-19. Status: decided by the owner.

- **Own runner, not Pydantic Evals.** Stopping at the daily quota and continuing the next day would still be our own code, and the package installs `pydantic-ai-slim`.
- **No LLM judge for the simplifier for now.** Lost meaning and unnatural Japanese are therefore not measured. Claude Code (`claude -p`) worked as a judge in a trial without an API key, but it has to run outside Docker and needs about 20 drafts labelled by the owner first.

## D33. Gemini 4 Hydrogen replaces Gemini 3.8 Flash

Date: 2026-12-19. Status: decided by the owner. Replaces the main model in D1 and the README comparison in D12.

- `gemini-4-hydrogen` is stable and [free on the free tier](https://aistudio.google.com/docs/pricing). Neon is paid only.
- Its free-tier limits are the same as for 3.8 Flash: 20 requests a day, 5 a minute, 250K tokens a minute (owner, AI Studio).
- **Output limit of 32,768 tokens for the main role** (owner), because thinking tokens count towards it on [Gemini 4](https://aistudio.google.com/docs/whats-new-gemini-4-neon). The request timeout goes from 3 to 5 minutes (owner).
- Evals use the output limit of the model being measured, so Flash-Lite keeps 8,192 and its baselines stay comparable.

## D34. Only major fidelity problems fail a draft

Date: 2026-12-19. Status: decided by the owner. Changes D21, where every reported problem failed the draft.

- Why: run 37b90de0b9a4 rejected an SCP story over 薬の効果 for 副作用 and 画面 for ログ. The same two sentences in an earlier draft had not been reported.
- The fidelity checker marks each problem major or minor (prompt version 5). Minor ones are stored and shown, and go to the simplifier only when the draft is retried anyway.
- Pronouns count as N5 in the level check, so that the grader does not push the simplifier to replace 俺: one draft turned "I" into "we".
- The SCP simplifier prompt (version 2) keeps a plot-critical hard word as a topic word, and keeps who is speaking.
