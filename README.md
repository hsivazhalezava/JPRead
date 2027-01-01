# Japanese Daily Digest

A local app that turns one openly licensed Japanese article a day into a lesson at your JLPT level: adapted text with furigana, audio, a glossary and translations. For personal use.

Work in progress. Lessons from Wikinews and SCP stories work from start to finish, and Tadoku graded books can be listened to and read as they are. You can save words and export them for Anki, get feedback on your translations, and paste your own text. The UI is made for a desktop window from 1920 x 1080. What is left is in [docs/ROADMAP.md](docs/ROADMAP.md).

## How it was made

Every lesson links to a page that shows how the pipeline got to it:

- the steps in order, each with its model, requests and time, and where a run stopped
- every draft of the rewrite, with the verdicts of the fact, level and fidelity checks
- why a draft was sent back: the problems are listed beside the text, and the words they are about are underlined
- what the next draft fixed
- the original beside the final text

A model rewrites the text, code and other models check it, and a draft that fails goes back with the exact problems. The page is there to show that this loop does something.

## What you need

- Docker with Compose
- A Gemini API key from [Google AI Studio](https://aistudio.google.com/). The free tier is enough for the default settings. Google may use free-tier content to improve its products.
- A JLPT word list. It is not included: see [data/jlpt/README.md](data/jlpt/README.md) for the format.

## Run it

```sh
cp .env.example .env      # then set API_KEY_FREE, and TZ to your timezone
# save the word list as data/jlpt/jlpt_vocab.csv
docker compose up -d --build
```

Open http://127.0.0.1:8080 and press "Make today's lesson".

On the first start the app downloads the Wikinews archive, the JMdict dictionary and the SCP stories (200 MB). The Today screen shows the progress and lists anything that is still missing. A lesson takes a few minutes to make.

For fiction, choose SCP Foundation Japan as the source. The app takes short original Japanese works. Many are horror.

Settings has topics to leave out of lessons, from any source except Tadoku: sexual content and graphic self-harm. A model checks each text for them, so it can miss some.

To open a graded book instead, choose Tadoku as the source. Books need no API key or word list. The app takes the next unread one with narration from [tadoku.org](https://tadoku.org/japanese/free-books/), easiest first. Books are an exception: they do not follow the level in Settings, but start at `sources.tadoku.start_level` in `config.yaml` (2, about N4) and get harder.

To study your own text, paste it on the Library screen. It is never exported, but it is sent to Gemini like any other lesson, and so are the translations you ask feedback on. Google may use free-tier content to improve its products, so do not paste anything confidential.

## Development

You also need Python 3.15, [uv](https://docs.astral.sh/uv/), Node 24.15 or newer and pnpm 12. Stop the Docker app first (`docker compose down`): it must not share `data/` with a backend on the host.

```sh
docker compose up -d voicevox           # speech; without it lessons have no audio

# first terminal: API on 127.0.0.1:8000, docs at /docs
cd backend && uv run digest serve

# second terminal: app on 127.0.0.1:3000
cd frontend && pnpm install && pnpm dev
```

Frontend changes show up at once. The backend needs a restart, or start it with `--reload`.

Checks to run before a commit:

```sh
(cd backend && uv run ruff check . && uv run ruff format --check . && uv run pytest)
(cd frontend && pnpm typecheck && pnpm lint && pnpm test)
```

Tests use a fake LLM and make no network calls.

## Debugging

Run these from `backend/`. With the Docker app, put `docker compose exec backend` in front and leave out `uv run`.

| Command | What it shows |
|---|---|
| `uv run digest show <run id> --drafts` | Every draft of a run, and why it was accepted or sent back |
| `uv run digest run` | Makes a lesson in the terminal, with progress messages. `--source scp_jp` for a story, `--source tadoku` for a book |
| `uv run digest run --resume <run id>` | Continues a paused, failed or interrupted run |
| `uv run digest speech <lesson id>` | Makes missing audio |
| `uv run digest forms "<sentence>"` | Names the word forms of a sentence, such as past or te-form, without an LLM. Without a sentence it goes through the saved lessons |
| `uv run digest sync` | Updates the words of saved lessons after a change to the code or the word list, without an LLM. `--dry-run` only says what would change |
| `uv run digest budget` | LLM requests used and left today, and what this month cost |

The run id is in the address of the "How it was made" page, which shows the same details in the browser. `docker compose logs -f backend` follows the server log.

Common problems:

- **The button to make a lesson is disabled.** The Today screen says what is missing. `GET /api/status` has the same information.
- **The lesson is paused.** The daily limit of LLM requests is used up. It resets at midnight Pacific time. Resume the lesson on Today, or on a later day under "Unfinished lessons" in Library.
- **The monthly spending limit was reached.** Raise it in Settings and press Resume, or wait for the next month.
- **Gemini 503.** The model is overloaded. Finished steps are saved, so try again later.
- **No audio.** VOICEVOX was not running. Start it and press "Make audio" in the Listen step of the lesson.
- **"Today" is the wrong day in Docker.** Set `TZ` in `.env`.
- **Database errors after an update.** There are no migrations. Deleting `data/digest.sqlite` fixes it, but also deletes your lessons and today's request count.

[config.yaml](config.yaml) says which model each step uses. The default profile, `lite`, uses Gemini 3.5 Flash-Lite, and Gemini Helium to check grammar while enough of its free requests are left.

A second profile, `main`, is for paid models. It is not set up: choose its models in `data/config.local.yaml`, set their key in `.env`, and set `LLM_PROFILE=main`. It can use any API that is compatible with OpenAI's chat completions, and [the LLM docs](docs/areas/llm.md#setting-up-main) have an example. `lite` never uses a paid key. The same file can change any other setting: it has the structure of `config.yaml` and is merged over it.

The app stops before it spends more than 5 EUR a month. Change the limit in Settings. It counts `main` at list prices. `lite` is not counted, so keep the project of `API_KEY_FREE` unlinked from any billing account: otherwise its requests cost money that the app does not see. For a second limit on Google's side, set a spend cap in AI Studio.

Tracing with [Langfuse](https://langfuse.com/) is optional: set the keys in `.env`.

## Where things are

| Path | Contents |
|---|---|
| `backend/digest/graph/` | The lesson pipeline (LangGraph) |
| `backend/digest/grading/` | Level and fact checks, furigana, glossary |
| `backend/digest/api/` | HTTP API and background runs |
| `frontend/src/features/` | One folder per screen |
| `prompts/` | LLM prompts |
| `data/` | Database, downloads and audio, mostly not in Git |
| [docs/areas/](docs/areas/) | How each part works, and why |
| [docs/ROADMAP.md](docs/ROADMAP.md) | What is still to be built |

## Licence and credits

The code is under PolyForm Noncommercial 1.0.0 ([LICENSE](LICENSE)). That does not cover lesson content or data, which keep their own licences:

- Articles: [Japanese Wikinews](https://ja.wikinews.org/), CC BY 4.0. Each lesson credits its article.
- Stories: [SCP Foundation Japan](http://scp-jp.wikidot.com/) by its authors, CC BY-SA 3.0 (some 4.0), from the [scp-wiki-jp](https://huggingface.co/datasets/TeamDelta/scp-wiki-jp) dataset by TeamDelta, CC BY-SA 4.0. Each lesson credits its author, and the adapted lesson is CC BY-SA 4.0. The texts in `evals/cases/simplifier_scp.yaml` are works from the wiki, credited there.
- Books: [free Tadoku books](https://tadoku.org/japanese/free-books/) by NPO多言語多読, CC BY-NC-ND 4.0. Shown unmodified and not included in this repo. Each lesson names the authors.
- Dictionary: [JMdict](https://www.edrdg.org/wiki/index.php/JMdict-EDICT_Dictionary_Project) by the Electronic Dictionary Research and Development Group, CC BY-SA 4.0.
- Counter readings: the rules are adapted from [ichiran](https://github.com/tshatrov/ichiran) by Timofei Shatrov, MIT ([notice](backend/digest/grading/ichiran.LICENSE)).
- Word levels: the JLPT word list, partly from [JLPT vocabulary by level](https://www.kaggle.com/datasets/robinpourtaud/jlpt-words-by-level) by Robin Pourtaud, CC BY-NC 4.0, from the lists by Jonathan Waller.
- Speech: [VOICEVOX](https://voicevox.hiroshiba.jp/), default voice `VOICEVOX:剣崎雌雄`.
