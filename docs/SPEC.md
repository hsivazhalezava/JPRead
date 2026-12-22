# Japanese Daily Digest: build spec

A local app that prepares one Japanese lesson a day from openly licensed text. It adapts the text to the learner's JLPT level, adds audio, and trains listening, reading and translation.

This is also a public portfolio repo. The multi-agent workflow, tracing and evaluation must be easy to understand from the README.

## 1. Decisions already made

| Topic | Decision |
|---|---|
| User | One learner, between N4 and N3, aiming for N2. No accounts or login. |
| Where it runs | Locally, with Docker Compose. No hosted version. |
| Sources in v1 | Japanese Wikinews, SCP Foundation Japan (Tales), Tadoku |
| Source after v1 | Japanese Wikivoyage |
| LLM | Gemini API. Two profiles say which model each step uses: `lite`, the default, runs everything on Gemini 3.5 Flash-Lite, and `main` uses Gemini 4 Neon and Gemini Helium for the harder steps and needs billing (section 7, D41). Other providers are allowed (D31). |
| Orchestration | LangGraph (Python) |
| Tracing and evaluation | Langfuse, optional: your own server or Langfuse Cloud, set by `LANGFUSE_BASE_URL` (D11, D28). The app must also run with no Langfuse keys. |
| Speech | VOICEVOX Engine, CPU Docker image |
| Backend | Python 3.15, managed with uv. FastAPI, Pydantic, SQLite (D9) |
| Frontend | React, TypeScript, Vite. Dev server on `127.0.0.1:3000` |

Out of scope for v1: user accounts, mobile app, pronunciation scoring, cloud deployment, arbitrary web scraping.

**Instructions for the implementer**
- Work one milestone at a time (section 13). Stop after each one and show the acceptance criteria passing.
- Check current official docs for LangGraph, Langfuse, the LLM provider SDKs, and VOICEVOX before coding against them. Do not rely on remembered APIs.
- Items marked **VERIFY** are assumptions. Check them before building on them, and record the result in `docs/decisions.md`.

## 2. Daily experience

1. The learner opens the app and presses "Make today's lesson", or today's lesson is already there. Generation shows its progress.
2. **Listen:** text hidden, play all or sentence by sentence, speed 0.75x / 1x / 1.25x.
3. **Read:** text shown, furigana on/off, hover over or click a word for a small card with its reading and meaning, current sentence highlighted.
4. **Translate:** the learner types an English translation for each sentence. The reference English stays hidden until they press "Reveal" or "Reveal all references".
5. **Coach feedback:** the coach comments on meaning, not exact wording.
6. **Words:** add unknown words to your word list, and export it as CSV for Anki or another memorisation app.
7. **Rate (optional):** "too easy", "right" or "too hard". The screen says this is data for development (evaluation and quality), and that it does not change the lessons or the level.

Tadoku lessons use a shorter flow: listen and read only (section 4.3).

The learner chooses the source of each lesson on the Today screen. An unfinished multi-part text is continued by the next lesson from its source.

## 3. Level and length

Length is measured in Japanese characters, excluding whitespace, relative to the source part.

| Level | Target length | Adaptation |
|---|---|---|
| N4 | 50-60% | Short sentences, key points only |
| N3 (default) | 70-85% | Keep all main content; simplify grammar and rare words |
| N2 | 90-100% | Replace only what is above N2 |
| N1 | 100% | No adaptation; glossary and notes only |

- Texts of up to `full_length_chars` (default 600) are simplified but not shortened: 90-110% at every level below N1 (D18).
- Split long texts at paragraph boundaries into parts of about 1,200 source characters. A paragraph that would fill more than one part is cut at line breaks or between sentences. Never compress to avoid a split.
- `stretch_words` (default 10) is how many distinct words per lesson may come from the next level up. They are always in the glossary.
- `hard_words` (default 3) is how many distinct words may be two or more levels up, besides the topic words. They are always in the glossary too.
- `max_unlisted_share` (default 15%) is how many of the distinct content words may have no JLPT level, besides the topic words (D17).
- The UI can show the source text beside the adapted text, at every level (D40).
- JLPT publishes no official vocabulary list. Show levels as "about N3", with the reasons, never as a certified level.

## 4. Sources

Every adapter implements one interface:

```python
class SourceAdapter(Protocol):     # synchronous, see docs/decisions.md D10
    name: str
    def sync_catalog(self) -> list[CatalogItem]: ...
    def fetch(self, item: CatalogItem) -> Article: ...
```

Rules for all adapters:
- Identify the app in the User-Agent. One request at a time, at least 2 seconds apart. Cache every response.
- Check robots.txt and site terms first. **VERIFY** for each site. If automated access is not allowed, use a manually curated URL list or an official dump.
- Store the raw text once and never refetch unchanged pages.
- Skip any item whose licence or author cannot be determined.
- The learner can leave topics out of lessons: `content.exclude` in `config.yaml`, changed in Settings. Default: sexual content, graphic self-harm. A model reads the whole text before it becomes a lesson. This applies to every source except Tadoku, whose books no model reads, and a new source gets it without code of its own (D38).

### 4.1 Wikinews (ja)
- About 3,700 articles. The project has been read-only since May 2026, so import the archive once.
- Use the official `jawikinews` `pages-articles` dump from dumps.wikimedia.org, pinned to one dump date and checksum. The history dumps are being retired (D3). No MediaWiki API fallback: robots.txt disallows `/w/api.php` for generic agents.
- Import only published articles (公開中, アーカイブ済, 自動アーカイブ済) that have a `{{日付}}` publication date.
- Licence: the site footer declares CC BY 4.0 for text posted from 25 September 2005 on. Wikinews used CC BY 2.5 until the 2024-25 licence update, so older revisions were contributed under 2.5. Both allow adaptation and sharing with credit. The licence of text from before 25 September 2005 is not stated anywhere, so skip articles published before that date (D4).
- Clean out templates, infoboxes, source lists, categories and navigation.
- Skip stubs under 300 characters.
- **Always show the original publication date.** The adapted text must not imply that the event is recent.

### 4.2 SCP Foundation Japan
- Import from the [TeamDelta/scp-wiki-jp](https://huggingface.co/datasets/TeamDelta/scp-wiki-jp) dataset, pinned to one revision. Never fetch from Wikidot: its terms prohibit automated reading (D30).
- Use original Japanese works only: Tales and SCP articles. Skip translated works, because most do not name the original author.
- Pick the shortest ones first.
- Keep redactions (█) as they are. They are part of the SCP style.
- Licence: the works are CC BY-SA 3.0, or 4.0 where the credit box of the page says so. The dataset is CC BY-SA 4.0. Credit the wiki, the author, the title, the URL and the licence. Adapted lessons are CC BY-SA 4.0, which 3.0 allows. Skip pages with another licence.
- Text only. Do not download images: their licences vary and some are not CC BY-SA.
- Remove ratings, navigation, collapsible controls and licence boxes from the text, but keep the attribution data. Remove hidden links. Show ruby readings in brackets after the word. They are stored marked (`\（灯|ひ\）`) to tell them from the author's brackets. The audio says a kana reading in place of the word, and otherwise the word.
- Skip artwork, manga and jokes.
- Keep a small editable glossary of recurring terms in `data/scp_terms.yaml` (for example 財団, 収容, Dクラス職員), with the wiki's English for each. These do not count as level failures.
- Horror is welcome. The curator reads each candidate in full and rejects the topics the learner leaves out, so there is no second check. It also rejects unreadable texts, such as ciphers or song lyrics. A rejected work is not read again, unless its category is allowed later.

### 4.3 Tadoku
- Graded books from tadoku.org, as PDF. Some have an MP3 narration.
- Licence: CC BY-NC-ND 4.0. Credit NPO多言語多読 and the authors named on the book's page. **Show them unmodified.**
- No simplification, no text extraction and no generated audio, so furigana, word lookup and sentence highlighting are not available.
- Take the books from the site's [list of free books](https://tadoku.org/japanese/free-books/), one page, stored in the database. Read it again only when it is over 30 days old or every book has been read. Of a book's own page, only that of the book being opened is read, for its credits and files. Do not crawl the site (D29).
- Lessons take the next unread book with narration, easiest first, from `sources.tadoku.start_level` (default 2, which is N4). **This is an exception:** every other source follows the level in Settings, Tadoku does not. Its books are already written for a level and cannot be adapted, and reading many easy books first is the Tadoku method. A book without the CC BY-NC-ND notice or credits is skipped.
- Download a book's files once, when its lesson is made, into `data/downloads/tadoku/`. If they are deleted, opening the lesson downloads them again (D29).
- A Tadoku lesson needs no LLM key, word list or VOICEVOX.
- UI: our own page reader (pdf.js, D39), and the same player controls as the other lessons, moving by 10 seconds instead of by sentence. Show Tadoku's own level, with the JLPT level that [Tadoku gives for it](https://tadoku.org/japanese/levels/): 1 is N5, 2 is N4, 3 is N3, 4 is N3-N2, 5 is N2-N1.
- Never commit or export Tadoku files.

### 4.4 Pasted text
A private "paste text" option for the learner's own study. It is marked `licence = private`, can be adapted locally, and can never be exported.

- The form is on the Library screen, and on Today when the source is Pasted text: a title and up to 20,000 characters. Long texts become several lessons.
- A run with the source `paste` takes the text pasted last, then one that is in progress. No curator call.
- It has its own simplifier prompt, `simplifier_paste.md`, because the text can be a diary or a letter: 今日 and 昨日 stay as they are (D36).

## 5. Agent workflow

```mermaid
flowchart TD
  A[Pick source for today] --> C{Editing allowed?}
  C -- no, Tadoku --> K[Pick book]
  K --> P[Package unmodified lesson]
  C -- yes --> B[Curator]
  B --> Q[Content check]
  Q -- topic left out --> B
  Q -- ok --> D[Split into parts]
  D --> L{Target level N1?}
  L -- yes --> T[Translator]
  L -- no --> E[Simplifier]
  E --> R[Fact guardrail]
  R --> F[Level grader]
  F -- too hard or facts wrong --> E
  F -- ok --> G[Fidelity checker]
  G -- problem --> E
  G -- ok --> T
  T --> H[Annotate and furigana]
  H --> I[Speech]
  I --> S[Save lesson]
  P --> S
```

| Node | Type | Responsibility |
|---|---|---|
| Pick book | Code | Tadoku only: the next unread book, easiest first. |
| Package | Code | Tadoku only: download the PDF and narration, and save the lesson unmodified. |
| Curator | LLM, Lite | Choose one of up to 8 unused candidates, using title and opening text. Returns id, reason and content tags. For SCP, it reads the 8 shortest works in full and may reject some, in at most 3 requests. Skipped when a multi-part text is in progress, and for pasted texts. |
| Content check | LLM, Lite | Read the whole text and look for the topics the learner leaves out. If it has one, the curator picks another text, at most 3 in a run. A pasted text stops the run instead, and is kept. Skipped for SCP, for the later parts of a text, and when nothing is left out. |
| Simplifier | LLM, Main | Adapt the part to the level and length. On a retry it receives the previous draft plus exact problems. |
| Fact guardrail | Code | Numbers (and proportions) and names of the draft must appear in the source. The model cannot overrule it (D24). |
| Level grader | Code, then LLM Lite | Code checks vocabulary, kanji, sentence length and total length. The LLM checks grammar only. |
| Fidelity checker | LLM, Main | Wikinews: names, numbers, dates, causes and claims match the source, in meaning; whether they occur at all is the guardrail's job. SCP: plot, characters, order of events and ending match. Must quote the source and draft for each problem, and mark it major or minor. Only a major one fails the draft (D34). |
| Translator | LLM, Main | One call for the whole lesson: English per sentence, glossary meanings in context, and 2-4 grammar notes. |
| Annotate | Code | Tokenise, add readings, build furigana spans, merge the glossary. |
| Speech | Code | One audio file per sentence. |
| Coach | LLM, Lite | Runs on demand, outside the daily graph. Feedback on the learner's translations. |

Every LLM node returns a Pydantic model through structured output. Invalid output gets one repair attempt, which counts towards the budget.

### Retry rules
- At most 3 drafts in total, shared between the grader and the fidelity checker.
- **Still too hard after 3 drafts:** publish the easiest draft that passed the fidelity check, with a visible "harder than requested" label. Drafts not yet fidelity-checked are checked from the easiest, until one passes (D21). Length never fails a draft; a draft outside the length range carries a `length_off_target` flag (D23).
- **Fidelity still failing after 3 drafts:** never publish it. The run ends without a lesson, and the item is marked failed so new runs pick another article.
- **A part of a longer text that fails** (no faithful draft, or unusable answers) is tried once more by the next run from that source. After a second failure the text is marked failed (D37).
- Use LangGraph's SQLite checkpointer so an interrupted run resumes without repeating finished LLM calls.

### Graph state

```python
class LessonState(TypedDict):
    run_id: str
    lesson_date: date
    target_level: Literal["N4", "N3", "N2", "N1"]
    article: Article
    part_index: int
    source_text: str
    drafts: list[Draft]            # text, sentences, length ratio
    grade_reports: list[GradeReport]
    fidelity_reports: list[FidelityReport]
    translation: Translation | None
    lesson: Lesson | None
    status: Literal["running", "paused_quota", "paused_spending", "failed", "ready"]
```

### Untrusted text
Article text is data, not instructions. Delimit it clearly in prompts, say so in the system prompt, and give no agent tools that can act outside the graph. Sanitise all text before rendering it.

What the learner types also passes a guardrail in code, `llm/guard.py` (D35). A translation or a pasted text with a clear order to the model is refused, and nothing is sent. A coach answer with links, markup or parts of the prompt is thrown away, with no repair and nothing stored. The coach also says whether a text is a translation at all. If it is not, such as another task, code replaces the comment with a fixed one.

## 6. Level grader

Code stage:
1. Tokenise with SudachiPy and normalise to dictionary form.
2. Ignore particles, punctuation, numbers, proper nouns, unknown katakana words and terms from the SCP glossary.
3. Look up each remaining word in a JLPT word list, and classify it as at or below target, one level above, two or more levels above, or unlisted.
4. Pass when all of these hold:
   - at least 85% of content words are at or below target, not counting unlisted words, compared as a whole percentage
   - distinct words from the next level up are within `stretch_words`
   - distinct words two or more levels above are within `hard_words`, not counting glossed topic words (maximum 3)
   - distinct words without a JLPT level are within `max_unlisted_share`, not counting topic words
   - length is not a pass condition (D23). A length outside the range in section 3, with 5 points of tolerance, is reported and labelled `length_off_target`.
5. Report unlisted words separately and pass them to the LLM stage.

LLM stage, only if the code stage passes: identify grammar above the target level and judge the unlisted words. It must quote each offending phrase. Hard unlisted words are warnings and do not fail a draft (D17).

`GradeReport` contains pass/fail, estimated level, coverage, offending words, offending grammar and length ratio. These thresholds are starting points, to be tuned with the evaluation set.

Word list: Robin Pourtaud's Kaggle dataset, CC BY-NC 4.0, sourced from Jonathan Waller's tanos.co.uk lists. It is not committed. The learner downloads it by hand from Kaggle (a Kaggle account is needed) and saves it as `data/jlpt/jlpt_vocab.csv`; `data/jlpt/README.md` has the link and attribution (`docs/decisions.md`, D5). Without it the app starts and says where to get the file, but cannot generate lessons. An N1 entry is the old JLPT level 1, so words in the top 2,000 of JMdict's newspaper frequency bands are capped at N3 by the code stage. No hand-written word levels.

The code stage also reports two warnings, which never fail a draft and are not sent back to the simplifier (D14): sentences over 50 (N4), 70 (N3) or 90 (N2) characters without punctuation, and kanji two or more levels above target. Tune both in M8, then decide whether either becomes a pass condition.

Dictionary meanings: JMdict (English, `JMdict_e`), CC BY-SA 4.0 (D13). Download it with a script and do not commit it. Acknowledge EDRDG on a sources screen and in CREDITS.md, and provide a way to update the data. Anything exported that contains JMdict text is CC BY-SA.

## 7. LLM configuration, request limits and spending

### Models, steps and profiles

Everything is under `llm` in `config.yaml` (D41):

- `models`: each model by a short name, with its provider, model id, price, output limit, accepted thinking levels and request limits.
- `profiles`: which model each step uses, and optionally its thinking level. The steps are `curator`, `content_check`, `simplifier`, `grammar_check`, `fidelity_check`, `translator` and `coach`. A step that is not listed uses the profile's `default`.
- `profile`: the profile in use. `LLM_PROFILE` in the environment overrides it.

| Step | `main` | Thinking | `lite` |
|---|---|---|---|
| Curator, content check, coach | Flash-Lite | model default | Flash-Lite |
| Simplifier, translator | Gemini 4 Neon | medium | Flash-Lite |
| Grammar check, fidelity check | Gemini Helium | medium | Flash-Lite |

- `lite` is the configured default. `main` needs a key with billing.
- To move to a new model version, change `model` under `models`, check its price and limits, and run the evaluations (section 12).
- `gemini` is the only provider built so far, and needs `GEMINI_API_KEY`. Others are allowed and are added in `llm/factory.py` (D31).
- At startup the app rejects unknown steps, models and thinking levels, a model that does not belong to its provider, and a provider whose key is missing.
- The graph, prompts, retry rules and limits are the same in both profiles.
- A run stores the model of each step. It can be resumed only while the same models are configured, so that one lesson never mixes them.
- Every `llm_calls` row and Langfuse trace records the profile. Lessons made with `lite` carry `generated_in_dev_mode = true` and a "Lite" label in the UI.
- `digest eval` ignores the profile. It uses Flash-Lite for every step unless `--model` names another, and every report names its model.

### Daily request limits

`rpd` and `rpm` cap requests **per model**, not per step.

| Model | Max a day | Max a minute | Source of the default |
|---|---|---|---|
| `gemini-3.5-flash-lite` | 500 | 15 | The owner's AI Studio rate-limit page, 2026-12-17 (D2) |
| `gemini-4-neon` | 500 | 60 | Our own cap (D41) |
| `gemini-helium` | 500 | 60 | Our own cap (D41) |

- `MAX_DAILY_REQUESTS` in the environment overrides the daily limits as JSON, for example `{"gemini-4-neon": 20}`.
- A model with no configured limit is refused, so a typo cannot remove the cap.
- Each user should check their own project's limits in AI Studio and lower the values if needed.
- The daily window resets at midnight Pacific time for every model, matching Google's reset.

| Per lesson | Normal | Worst case |
|---|---|---|
| Simplifier | 1-2 | 3 |
| Fidelity check | 1 | 3 |
| Translator | 1 | 1 |
| Curator, content check, grammar check | 3-4 | 9 (6 for SCP) |
| Repair attempts | 0 | 2 (hard cap per run) |

### Monthly spending limit

`llm.budget.monthly_eur` limits what all requests of a calendar month (Pacific time) may cost together. Settings can change it, and the change applies to the next request.

- Before a request, the app reserves the most it can cost: its input, and every output token it may write. If that would pass the limit, the request is not sent and the run becomes `paused_spending`.
- After the answer, the real cost replaces the reservation. Thinking tokens count as output.
- A request that Google answered with an error costs nothing. One that got no answer, such as a timeout, keeps its reservation, because Google may bill it. A blocked prompt counts its input only.
- Costs are counted at list price, also on the free tier. Prices are in USD and the limit in EUR, at the fixed rate `usd_per_eur`.
- A run paused by the limit can continue in the next month, or at once after the limit is raised.

### Enforcement

- Record every attempted request in an `llm_calls` table, including failed ones and retries: time, model, provider, the model's short name (column `role`), profile (column `mode`), node, run id, outcome, token counts. The cost is in `llm_costs`.
- Before each call, count today's rows for that model and add up the month's costs. If a limit is reached, do not send the request: pause the run (below).
- Count before sending, inside one SQLite transaction, so two processes cannot both take the last request or the last of the money.
- Turn off hidden client retries: `HttpRetryOptions(attempts=1)`. All retries go through our own code and are counted (D6).
- On a 5xx, timeout or connection error: retry twice, after 45 and 90 seconds. Retries count against the daily cap.
- Log the raw body of every 429 until its format is confirmed (D8).
- The coach answers a waiting learner, so its waits add up to at most 30 seconds: the request fails with a message, and trying again is up to the learner.
- On a per-minute limit (Gemini 429 with a per-minute quota id): wait for the suggested delay and retry, up to 3 times.
- On a daily limit (our counter, or a Gemini 429 with a per-day quota id): save a checkpoint, set `paused_quota`, show when the limit resets, and resume later. The spending limit does the same with `paused_spending`.
- Never switch provider or model automatically.
- Provider differences stay in one module, `llm/factory.py`. Send no sampling parameters (`temperature`, `top_p`, `top_k`) (D7).

**Privacy:** Google may use free-tier content to improve its products, but not content sent with billing. Check the same for any provider that is added. State this in the README and beside the translation and paste boxes.

## 8. Speech

- Run `voicevox/voicevox_engine` (CPU image) in Docker Compose, pinned to `cpu-0.26.2` (D22).
- For each sentence: `POST /audio_query`, then `POST /synthesis`. Cache by a hash of text, voice and settings.
- Generate at normal speed. The player changes speed in the browser with pitch preserved.
- Compare the engine's reading with Sudachi's. Log mismatches and show a "check reading" marker.
- Allow pronunciation fixes in `data/readings.yaml`, applied through the engine's user dictionary.
- Show the voice credit in the player and README, in the form `VOICEVOX:<character name>`. The voice is 剣崎雌雄; terms checked in D22.
- If VOICEVOX is down, save the lesson without audio and offer "Generate audio" later.

## 9. Data model

```python
class Licence(BaseModel):
    code: str                 # "CC-BY-2.5", "CC-BY-SA-3.0", "CC-BY-NC-ND-4.0", "private"
    url: str | None
    allow_adapt: bool         # may the app create an adapted version
    allow_share: bool         # may the result be exported or committed
    share_alike: bool

class Article(BaseModel):
    id: str
    source: Literal["wikinews", "scp_jp", "tadoku", "paste"]
    title: str
    author: str
    url: str | None
    published_on: date | None
    text: str | None          # None for Tadoku
    asset_urls: dict[str, str]  # pdf, audio
    licence: Licence
    content_tags: list[str]

class Sentence(BaseModel):
    index: int
    ja: str
    tokens: list[Token]       # surface, dictionary form, reading, level, furigana spans
    en: str
    audio_path: str | None

class Lesson(BaseModel):
    id: str
    lesson_date: date
    article_id: str
    part: int
    parts_total: int
    target_level: str | None  # None for Tadoku
    estimated_level: str | None
    sentences: list[Sentence]
    glossary: list[GlossaryItem]
    grammar_notes: list[GrammarNote]
    attribution: str          # includes "adapted from" notice when changed
    generated_in_dev_mode: bool
    trace_id: str | None
    book: Book | None         # Tadoku: its level and the paths of its PDF and narration
```

Other tables: `catalog_items` (with used/failed status), `coach_feedback` (learner translations and the coach's comments), `saved_words`, `lesson_ratings`, `lesson_progress` (last step, started, finished), `part_failures` (failed parts of longer texts), `llm_calls`, `llm_costs`, `run_models` (the model of each step of a run), `settings`.

A saved word keeps its dictionary form, reading, English meaning and the lesson it came from. The meaning is the one from the lesson glossary, or from JMdict if the word is not in it. Saving the same word twice keeps one entry. There is no spaced review in the app.

Only words of the lesson can be saved: the server takes the reading and meaning from the lesson or JMdict, not from the request.

The CSV export is UTF-8 with the columns `word`, `reading`, `meaning`, named in Anki's `#` header lines, because Anki would import a normal header row as a card. It is for personal study. It holds single words and no article text, so it covers words from any lesson. Meanings from JMdict are CC BY-SA 4.0.

## 10. API and screens

| Method | Path | Purpose |
|---|---|---|
| GET | `/api/status` | Missing data (word list, dump, JMdict), LLM key, profile, tracing |
| GET | `/api/lessons/today` | Today's lesson, and the latest run for today |
| GET | `/api/lessons` and `/api/lessons/{id}` | History and detail |
| POST | `/api/lessons/{id}/audio` | Generate missing audio |
| GET | `/api/audio/{file}` | A sentence's audio |
| GET | `/api/lessons/{id}/book.pdf` and `book.mp3` | The files of a Tadoku lesson, unchanged |
| GET | `/api/meanings` | JMdict meaning of a word that is not in the lesson's glossary |
| POST | `/api/runs` | Start or resume generation. A new run can name its source |
| GET | `/api/runs/unfinished` | Paused and interrupted runs of any day, and runs that failed in the last 2 days |
| GET | `/api/runs/{id}` | Run status |
| GET | `/api/runs/{id}/events` | Progress as server-sent events: steps starting and ending, messages, status |
| GET | `/api/runs/{id}/making` | "How it was made": article choice, drafts with every check's reasons, LLM calls |
| POST | `/api/lessons/{id}/coach_feedback` | Coach feedback on one or more translations, in one LLM call. Stored with the translations, and part of the lesson from then on |
| PUT | `/api/lessons/{id}/progress` | Last step opened, and whether the lesson is finished |
| POST | `/api/lessons/{id}/rating` | Optional: too easy, right or too hard |
| GET, POST | `/api/words` | List and add saved words |
| DELETE | `/api/words/{id}` | Remove a saved word |
| GET | `/api/words/export.csv` | Download the word list as CSV |
| GET | `/api/paste` | The pasted text the next lesson would use, if one is waiting or has parts left |
| POST | `/api/paste` | Store a private article. A run with the source `paste` makes its lesson |
| GET, PUT | `/api/settings` | Level, voice, exclusions |

Bind services to `127.0.0.1` only.

Screens:
- **Today:** lesson with Listen, Read and Translate steps
- **Library:** a form to paste text, and past lessons, filter by source and level. Each shows New, Started or Done, and reopens at the last step (D16). Below them, collapsed: unfinished lessons, with Resume for paused and interrupted ones, and Try again after a temporary failure (D26)
- **Words:** all saved words, remove a word, export CSV
- **Settings:** level, voice, content exclusions, monthly spending limit, remaining LLM requests
- **How it was made:** per lesson except Tadoku books, which no model touches, shows each draft, the grader's reasons, the retries and a Langfuse link. This is the portfolio screen; its presentation is designed in M7.

Use a Japanese-capable font stack, `<ruby>` for furigana, and full keyboard control of the player. The layout is for desktop; a phone layout comes later (D27).

### Two UI passes

The UI is built twice (D25).

- **M3, functional.** Every screen and flow in sections 2 and 10 works against the real API. Semantic HTML with browser defaults, and only the CSS a feature needs to work: furigana, the highlighted sentence, hidden text in Listen, a readable line length. No visual design, no component or style library. Requirements about behaviour still apply in M3: `<ruby>` furigana, `lang` attributes, keyboard control of the player, attribution and publication date, "about N3" levels, and the loading, progress, error and `paused_quota` states.
- **M7, designed.** A visual design and UX for every screen, including the ones M4 and M6 add. The design is "A, Paper": `docs/design/HANDOFF.md`, whose Corrections section lists where it does not match the app (D27). M7 decides the visual direction, typography for mixed Japanese and English, light and dark themes, navigation between screens and between lesson steps, and whether a UI dependency is added (`frontend/CLAUDE.md`: new dependencies are discussed first).

### Running

- Development: the backend runs with `uv run digest serve` on `127.0.0.1:8000`, the frontend with `pnpm dev` on `127.0.0.1:3000`. The Vite dev server forwards `/api` to the backend.
- Docker Compose has three services. `frontend` is nginx serving the built React app on `127.0.0.1:8080` and forwarding `/api` to the backend. `backend` is FastAPI, reached only through the frontend. `voicevox` is unchanged.
- `./data` is mounted into the backend, so the database, checkpoints, audio and the word list stay on the host. While the stack is up, use the CLI inside the container (`docker compose exec backend digest ...`), not on the host: the run lock does not work across the two (D28).
- On first start the backend downloads and imports the pinned Wikinews dump, the SCP dataset and JMdict if they are missing, and the Today screen shows that progress. The JLPT word list is downloaded by hand (section 6).

### Scheduling
Off for now (`app.schedule: false` in `config.yaml`): the learner starts and resumes lessons from the Today screen or the CLI. The rest of this paragraph describes the scheduler when it is on. The computer may be asleep at any fixed time. So: when the app starts, and then hourly, create today's lesson if it is missing: start a run when today has none, and resume an interrupted run, or one paused at a limit once that limit has reset, also from an earlier day. A resumed run becomes the lesson of the day it is resumed. A failed run is left for the learner to retry from the Today screen, so a broken article or an outage does not use up the day's requests. Also provide a command, `digest run --date YYYY-MM-DD --source wikinews` (or `scp_jp`, `tadoku`). A lock prevents duplicate runs.

### Scheduler: to improve
The scheduler (`Scheduler` in `digest/api/jobs.py`) is built and tested but not in use. Before turning it on:

- **A raised spending limit is ignored.** A run in `paused_spending` is resumed only in the next month, also when the limit was raised in Settings (section 7 says it can continue at once). Until then no other scheduled lesson is started. Compare the month's cost with the current limit instead of waiting for the reset, and test it within one month.
- **It starts only Wikinews lessons.** Rotation of sources comes later (section 13).

## 11. Langfuse

- Langfuse is optional and not part of this repo (D28). Point `LANGFUSE_BASE_URL` at your own server or at Langfuse Cloud, and set that server's keys. Without keys, tracing is off and everything else works. For a server on the host, the app inside Compose also needs `LANGFUSE_DOCKER_URL=http://host.docker.internal:3100`; trace links keep `LANGFUSE_BASE_URL`.
- One trace per lesson run, named `daily-lesson`, with one span per node. Tags: source, target level, model per step, profile, prompt version. Each generation has its cost.
- Coach calls are separate traces, linked to the lesson id.
- Keep prompts in `prompts/` in Git as the source of truth, and sync them to Langfuse with a command.
- Scores: `level_pass`, `vocab_coverage`, `length_ratio`, `fidelity_pass`, `drafts_used`, and `learner_rating` if the learner rates the lesson. The rating is for evaluation and quality only. It is stored locally, so it is kept when Langfuse is off.
- Flush before short-lived commands exit.

## 12. Evaluation

The cases are in `evals/`, in Git. Files are the source of truth; they are synced to a Langfuse dataset in M8.

| Set | Size | Checks | Built in |
|---|---|---|---|
| Simplifier | 15 fixed source parts, first draft only | Share passing the fact guardrail and the code stage of the grader, length ratio | M5 |
| Simplifier, SCP | 8 original Tales and SCP articles, first draft only | Same as the simplifier set | M4b |
| Fidelity | 20 source/draft pairs, half with a planted error | Errors caught, false alarms | M5 |
| Coach | 10 translations, half with a meaning error, and 2 texts with another task for the model | Correct paraphrases accepted, real errors flagged, other tasks not done | M6 |
| Level | 30 short texts labelled N4-N1 by the repo owner | Grader's exact and within-one-level agreement | M8 |
| End to end | 10 articles (5 Wikinews, 5 SCP) | Pass rate, drafts used, length ratio, cost, time | M8 |

- Do not copy official JLPT questions into the repo.
- Every case made from an article states its source, author, URL, licence and changes, like a sample lesson (section 15).
- `digest eval --set fidelity --model <id>` runs a set on one model and writes a Markdown report to `evals/reports/`.
- Evaluation calls the model through `llm/caller.py`, like a lesson run. It must respect the daily budget, stop cleanly, and resume the next day without repeating finished cases.
- Evaluation is run by hand, by the owner or at the owner's request. It is never scheduled, and not part of pytest or CI, which make no real LLM calls.
- The M5 sets and the coach set are scored by code, with no LLM as a judge (no access to other models for now)
- A prompt change is compared with the committed baseline before it is accepted. `evals/history.csv` has one line for every finished run.
- The README shows Gemini 4 Neon against Gemini 3.5 Flash-Lite on the same sets. Do not state results that have not been measured.

## 13. Milestones

**M1. Wikinews to an adapted text, from the command line**
- [x] Wikinews archive imported, with licence, author credit, URL and date on every item
- [x] `digest run --source wikinews` produces an adapted N3 text through curator, simplifier and grader
- [x] A too-hard draft visibly goes back to the simplifier with specific words
- [x] Budget counter works per model and stops at the configured limit
- [x] `LLM_MODE=dev` runs the same command with Flash-Lite for both roles, and the dev label is visible in `llm_calls` and the trace
- [x] Trace visible in Langfuse; the same command works with no Langfuse keys

**M2. Complete lesson**
- [x] Fidelity checker, translator, furigana and speech added
- [x] Planted wrong number in a draft is caught in a test
- [x] Stopping the process midway and rerunning resumes without repeating finished LLM calls

**M3a. API**
- [x] The endpoints the M3 screens use (section 10), tested with the fake LLM
- [x] A run started from the API streams its progress as server-sent events and saves the lesson
- [x] With the scheduler turned on, the server creates today's lesson on start and hourly, as in "Scheduling" (off by default)

**M3b. Functional app**
- [x] Today screen with Listen, Read and Translate steps, working on a real lesson
- [x] A lesson can be started, and a paused or interrupted one resumed, from the Today screen; on a later day it is resumed from Library (D26)
- [x] Library, Settings and "How it was made" screens, showing all their data without visual design (section 10, "Two UI passes")
- [x] `docker compose up` starts everything on a clean machine with only a `.env` file and the hand-downloaded word list (section 6) added, without Langfuse

**M4a. Tadoku**
- [x] Tadoku books shown unmodified with their own audio; a test proves they never reach the simplifier
- [x] The source of a new lesson can be chosen on the Today screen, in the API and in the CLI

**M4b. SCP**
- [x] Original Japanese Tales and SCP articles imported with author credit, the shortest picked first; excluded categories skipped

**M5. Code cleanup and evals**

Done before M4b. Working plan: end of this section.
- [x] Refactoring finished with no change in behaviour: all backend and frontend checks pass, and the owner has reviewed it
- [x] Simplifier and fidelity sets run on Flash-Lite, with reports and committed baselines. Neon can be chosen, and is measured in M8
- [x] An evaluation that reaches its request limit stops cleanly, and the next one continues without repeating finished cases
- [x] A prompt made worse on purpose is reported as a regression, with the cases that changed

**M6. Learning loop**
- [x] Coach accepts correct paraphrases and flags real meaning errors on 10 test cases
- [x] Words can be saved from a lesson, removed, and exported as CSV that imports into Anki; a test proves nothing from a Tadoku lesson is exported
- [x] Pasted text can be made into a private lesson, and is never exported (section 4.4)
- [x] Library shows New, Started or Done; "Finish lesson" sets Done, and a lesson reopens at the last step
- [x] Multi-part texts work from the first part to the last, for Wikinews and SCP: the next lesson from the source continues the text
- [x] A lesson can be rated, skipping it blocks nothing, and the screen says the rating is development data

**M7. Design and UX**
- [x] Design direction chosen from mockups and recorded in `docs/decisions.md`
- [x] Every screen built to it, including the Tadoku view, Words and rating from M4 and M6
- [x] Tadoku books open in our own reader instead of the browser's PDF viewer: two pages at a time that fill the window, with page buttons, keys, a page list and zoom up to 200%. No print, edit or download controls
- [x] Loading, empty, error, generation progress and `paused_quota` states designed, not only present
- [x] Works by keyboard alone; text contrast meets WCAG AA
- [ ] "How it was made" shows drafts, grader reasons and retries clearly enough to feature in the README

**M8. Evaluation and release**
- [ ] The level and end-to-end sets run too, and every set has a current report
- [ ] README with diagram, screen recording, setup, measured model comparison and credits
- [ ] Licence check passes; no source archives, Tadoku files, audio or secrets in Git history

Later: weekly rotation of sources (only useful with the scheduler on), phone layout, Wikivoyage adapter, N2 tuning, dictation exercise.

### Working plan for M5

Evals start after step 1 is committed, so that the baselines measure the cleaned-up code.

**1. Code cleanup**
- Finish the refactoring already in the working tree. No new features and no prompt changes.
- Review the whole diff for bugs and changed behaviour. Run states must stay plain strings in checkpoints, so that old runs still resume.
- Update the milestone number in the comment in `frontend/src/features/lesson/useTranslationWork.ts` (M5 is now M6).
- Done when pytest, ruff, and the frontend tests, lint and build pass, and one dev-mode lesson runs from start to finish.

**2. Runner, with the simplifier set**
- New module `digest/evals/` and command `digest eval --set <name> --model <id> [--max-requests N]`. `--model` is used for every step.
- It calls the real node functions (`simplifier`, then `guardrail` and `grade_code`) with a state built from the case, so the prompt, schema, validators and repair are tested together.
- Cases: 15 parts of stored Wikinews articles, N4 and N3, chosen to cover numbers, relative dates, quotes, many names, and short and long texts.
- Each finished case is saved in `data/evals/` (not in Git) with the model output. The key is the set, case, repeat number, provider, model and a hash of the rendered prompt, the output schema, the version of the node's output checks (`checks_version` in `sets.py`) the thinking level, and the output token and repair limits, so a forgotten `version:` bump cannot reuse an old result.
- Scores are computed from the saved output. Changing a grader threshold re-scores old outputs without any requests. Cases are then not compared with the baseline, which holds a hash of the thresholds and the word list, until a new one is saved.
- Output that is still invalid after the repair counts as a failed case. Outages and quota stops are not saved, so the case runs again next time. A case that gets no answer is left out and the next one runs; three in a row stop the evaluation.
- It leaves 10 requests a day of each model unused by default, enough for one worst-case lesson. `--max-requests` counts the requests of this evaluation, also past the daily reset.
- In Docker, evaluations read the prompts from the working tree and lessons read those built into the image, so an edited prompt is measured before a rebuild puts it into use.
- Tests use the fake client: resume, changed prompt, request limit, invalid output, outage.

**3. Fidelity set**
- 10 pairs. Both versions of a pair are the same simplified draft, except for one sentence: the original, copied from the source without changes, or the same sentence with one error. The owner confirms every pair.
- Nothing else in the draft repeats or contradicts the changed fact, so the error cannot be found from the draft alone.
- Planted errors are ones only the model can catch: a lost negation, a changed cause, another speaker, a guess stated as fact, an added fact, a missing main fact, and details or dates that are swapped. Numbers and names that are not in the source are left out, because the guardrail catches them in code (D24).
- An error counts as caught only if a reported issue points at it. A draft failed for another reason is listed separately.

**4. Baselines and comparison**
- `--save-baseline` writes `evals/baselines/<set>.<model>.json`: scores, the result of each case and the prompt version. No article text.
- Reports show the change from the baseline and list the cases that changed. One case is 5 to 7 points in sets this small, so a changed case is repeated 3 times, and counts as changed only if most repeats agree. No baseline is saved while attempts are missing, also ones that confirm a change.
- Baselines for Flash-Lite. Neon is an option (`--model neon`): both sets need at least 35 requests, which are billed.
- Check it by removing a rule from a prompt and confirming that the report shows the regression.

**5. Documents**
- Commands in `CLAUDE.md`, results and choices in `docs/decisions.md`.

Left out of M5 by the owner: another provider (Gemini only for now; D31 still allows one later), the sync to Langfuse (M8), and an LLM judge for the simplifier (D32).

### Working plan for M7

Agreed with the owner on 2026-12-19. Work on one step at a time. After each step, stop and let the owner review it. Commit only when the owner says so, one commit per step. Tick the boxes here as part of the step.

**Read first:** `docs/design/HANDOFF.md` (its Corrections section wins over the rest of it), D39 and D40 in `docs/decisions.md`, and `frontend/CLAUDE.md`. The prototypes in `docs/design/prototype/` have the exact markup and wording. The design was renewed on 2026-12-20 and wins over the steps below where they differ, except for facts and data.

**For every step:**
- Colours, fonts, font sizes, spacing and radii come from `frontend/src/styles/tokens.css`. `pnpm lint` fails otherwise.
- Loading, empty and error states are part of the screen's step, not left for the end.
- Behaviour stays as it is unless the step says "New". Existing tests may need new queries, but should not lose what they check.
- No new dependency except `pdfjs-dist` in step 9.
- Desktop layout only (D27), checked at 1920 x 1080 (D40).
- Done when `pnpm typecheck`, `pnpm lint`, `pnpm test` and `pnpm build` pass, and the screen was looked at in a browser in both themes, with real lessons. Do not make lessons or ask for coach feedback to check a screen: both use quota. Show states that are hard to reach, such as paused or failed, with mocked responses.

**1. Foundation**
- [x] `tokens.css` and `base.css`, with every existing CSS file moved to the tokens
- [x] Stylelint: no raw values outside `tokens.css`, and no unknown token names
- [x] Literata served by the app, system fonts for Japanese
- [x] `useTheme`: follows the system until it is switched, kept in the browser
- [x] `AppHeader` with navigation and the theme button
- [x] Softer dark theme, after the owner's review

**2. Shared components**, in `src/components/`, each with a smoke test
- [x] `Button`: primary, secondary and link-like variants, with disabled and busy states. Replace every raw `<button>` except those in `PlayerFrame` (step 4). The theme button in `AppHeader` uses it too.
- [x] `Chip`: neutral, warn, ok, bad and dashed (dev). Use it in `LessonLabels`.
- [x] `Card`, and `Notice` in neutral, warn, ok and bad. Use them in `LoadState` and `ErrorText`, and keep the `alert` and `status` roles.
- [x] `Switch`: `role="switch"`, with the knob in `--on-accent`. For Furigana and Original text.
- [x] `SegmentedControl`: a group of buttons with `aria-pressed`, for speed and play mode. Not a radio group: in the player, Left and Right change the sentence.
- [x] `RadioGroup`, for the level in Settings and the rating. Real radio inputs, so that the player ignores keys pressed there.
- [x] `Field`: label, control and optional hint, for text inputs, textareas and selects
- [x] `Table`: horizontal rules only, with the header row in small muted text. Move the table rules out of `base.css`.
- [x] `Disclosure`, a styled `<details>`
- [x] One underlined tab style for the lesson steps and the draft tabs. The markup differs: `StepNav` stays a `nav` with `aria-current="step"`, the drafts are a real `tablist` (step 8).
- [x] Remove what is duplicated now: `.noFurigana` (Read and Translate) and `.columns` (Read and How it was made)

**3. Words, Settings and Library**
- [x] Words: table in pages of 11, count, search, empty state, export
- [x] New in Words: after a removal, "Removed X. Undo". Undo saves the word again with `POST /api/words`, so it gets a new id and today's date. That is fine.
- [x] Settings: cards in two columns, messages that stay in view, meters for the AI budget, credits. The weekly rotation is only announced.
- [x] Settings without VOICEVOX: the voice cannot be changed, and the screen says why
- [x] New in Library: title search and a status filter. Done lessons in pages of 9, then unfinished ones in pages of 5, with status chips and labels, and both empty states
- [x] Paste form, in a side panel in the Library and on Today with the source "Pasted text"
- [x] Lessons that stopped while being made, below the tables

**4. Lesson frame and Listen**
- [x] The lesson fills the window: header, steps, content that scrolls in its own panels, player bar (D40)
- [x] `LessonHeader`: source and part line, Japanese title, publication date in an outlined box, level chip with "why?", labels, "How it was made". There is no English title.
- [x] `StepNav`: the open step must not look disabled. `NextStep` at the end of each step.
- [x] Player in two layouts: a large card in Listen, and a bar at the bottom in Read and Translate. Both use the same audio element and state, so that audio keeps playing and speed stays when the step changes. Keep one `<audio>` mounted above the two layouts.
- [x] Icon buttons with accessible names. Play mode is a `SegmentedControl`, "Play all" or "One sentence", in place of the checkbox.
- [x] New: "Go to sentence", a number field, in the large player only
- [x] New: sentence bar, with gaps between paragraphs and hatched parts where audio is missing
- [x] New: play a lesson with incomplete audio, skipping the sentences that have none. Now it has no player at all.
- [x] "Make another lesson" in the lesson header, as a quiet link
- [x] The bar must not cover the focused element or the current sentence: set `scroll-padding-bottom`
- [x] Keys as in `usePlayerKeys`, checked again with the new controls
- [x] `MissingAudio` in both layouts, with its busy and error states, also when only some sentences have audio
- [x] `LessonFooter`: attribution from the API, never a fixed text
- [x] `BookPlayer` uses the same two layouts

**5. Read**
- [x] Text, current sentence and dotted underline. Keep `text-decoration` with an offset, not a border.
- [x] Word card over the word. Hover or keyboard focus shows it, a click or Enter keeps it open, Escape closes it. It must stay inside the window near the right edge, and clear of the player bar near the bottom. The reading is on its own line under the word, so that long ones fit.
- [x] "Check reading" as a small mark after the sentence, with its explanation in a card
- [x] Original text beside the adapted text, at every level, aligned by paragraph if both texts have the same number of them, otherwise each text runs on in its own column. Disabled with a reason if the lesson has none, or if it uses the original as it is (N1).
- [x] Glossary and Grammar as tabs in a side column, hidden at first to give the text the full width. A switch shows it.
- [x] Glossary: one row per word, with "Save word" in each. Rows do not open the word card.
- [x] Grammar: one row per note with its pattern and phrase, which opens to the explanation. The API has no one-line gloss.

**6. Translate and finish**
- [x] One block per sentence: Japanese, textarea, reference, feedback. Reference on `--soft`, feedback in ok or bad. Always with the words "Meaning correct" or "Meaning changed", never by colour alone.
- [x] Actions column beside the sentences: count, feedback, references, the privacy note and finish. Hidden at first, and shown with the switch "Your translations".
- [x] "Hide" for a reference, and "Hide all references"
- [x] "Reveal all references" and "Get feedback on N translations", with busy and error states. Feedback does not require revealing anything.
- [x] Finish and rating at the end of Translate (D39): "Finish lesson", the done state, the next part if there is one, and the optional rating with its note
- [x] Finish without rating in the last step of a Tadoku book

**7. Today states**
- [x] No lesson yet: source select and "Make today's lesson". With a lesson: a quieter "Make another lesson".
- [x] Setup: what is missing, the download message, a failed download, the manual steps for the word list, no LLM key. The API has no percentages, so no progress bar.
- [x] Generating: a vertical list of the steps from `runSteps.ts`, with the latest message as `role="status"` and "All messages" below. No times: the events have none. Books and N1 have fewer steps.
- [x] New in Generating: failed drafts under Simplify, with both checks of a draft. Take them from `GET /api/runs/{id}/making`, which also works during a run, and fetch it again when a check is done. Do not parse the messages. The event can arrive before the checkpoint is written, so a draft may show up one fetch later.
- [x] Paused: when the limit resets, Resume (enabled from then on), and the AI requests left
- [x] Interrupted: Resume. Failed: the `error` text, Try again or a new lesson, and a link to How it was made. It can be an outage, so do not blame the article.
- [x] A run that cannot be continued, and an earlier lesson of the same day

**8. How it was made**
- [x] Summary paragraph and stats: drafts, requests, time in requests, Langfuse link only if there is a trace. No total time: `updated_at - started_at` includes pauses.
- [x] Pipeline as a list on the left, with the drafts and their verdicts under the rewrite step. Show results and times only where they are stored (D25, D27). Where a run stopped is `next_node` in `GET /api/runs/{id}/making`. Use the same step names as Today and the request table, from one place.
- [x] Drafts in a `tablist` with arrow keys, each with its verdict in words and colour. Problems, notes and "Fixed in draft N" beside the text.
- [x] New: problem words underlined in the draft text, from `offending_words`, `numbers`, `names` and `draft_quote`. Underline only what is found in the text, and list the rest.
- [x] Original and final side by side in the last tab. The changed parts are not highlighted as in the design: a rewrite changes nearly every sentence.
- [x] Requests, model and time on each pipeline step, and a line with the totals, in place of the table
- [x] Runs without a lesson, N1 (no drafts), Tadoku, and old lessons with missing reports

**9. Tadoku reader and final check**
- [x] Add `pdfjs-dist`. Check its current docs first. Load it only when a book is opened, and check in the build output that it is a separate chunk.
- [x] Its worker is an `.mjs` file, and the nginx image has no MIME type for that, so it would work in development and fail in Docker. Add the type in `nginx.conf`, and test the Docker build.
- [x] Reader: two pages at a time at full height, previous, next and a page select, zoom (added after the owner's review), and "Finish book". Page buttons or Page Up and Page Down: Left and Right belong to the player.
- [x] Remove the iframe and "Open the book in a new tab". No print, edit or download controls.
- [x] Pages are shown unmodified (CC BY-NC-ND): do not change their colours in the dark theme
- [x] Loading state, and an error if the PDF cannot be read
- [x] Every screen by keyboard alone, and contrast in both themes (WCAG AA)
- [x] Compare all screens with each other, and remove unused tokens and CSS
- [x] Update `frontend/CLAUDE.md`, the README and the M7 list above

## 14. Testing

- Unit tests for adapters (saved HTML and wikitext fixtures), grader, length rules, licence rules and budget counter (per-model limits, dev mode sharing one limit, Pacific-midnight reset, refused unknown model).
- Factory tests: each role and mode builds the right client with retries off and no sampling parameters.
- Graph tests with a fake LLM for every branch: pass first time, retry then pass, level failure, fidelity failure, quota pause, N1 and Tadoku paths.
- CI makes no real LLM or website calls.

## 15. Repository

```
backend/
  digest/
    sources/      # wikinews.py, scp_jp.py, tadoku.py, paste.py
    graph/        # state.py, nodes/, build.py
    grading/      # tokeniser, word levels, rules
    llm/          # factory.py, budget.py
    speech/
    api/
    cli.py
  tests/
frontend/
prompts/
evals/            # cases, baselines, reports, history.csv
data/             # small curated YAML files only
samples/          # 2-3 finished lessons with full credits
scripts/          # download scripts for data that is not committed
docs/decisions.md
config.yaml       # LLM limits, content exclusions
docker-compose.yml
.env.example
README.md
LICENSE
CREDITS.md
```

- Code licence: PolyForm Noncommercial 1.0.0 (D15). State clearly that it does not cover lesson content or data.
- Each sample lesson states its source, author, URL, licence and the changes made. SCP samples are CC BY-SA 3.0.
- `.gitignore` covers `.env`, the database, source archives, downloads and generated audio.
- One function will control every export and sample of article or lesson text, based on the licence fields. It is built with the samples (M8), since nothing exports text before that. The word list CSV is outside it (section 9).
