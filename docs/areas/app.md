# Running the app, tracing and repository

## Running

- Development: the backend runs with `uv run digest serve` on `127.0.0.1:8000`, the frontend with `pnpm dev` on `127.0.0.1:3000`. The Vite dev server forwards `/api` to the backend.
- Docker Compose has three services. `frontend` is nginx serving the built React app on `127.0.0.1:8080` and forwarding `/api` to the backend. `backend` is FastAPI, reached only through the frontend. `voicevox` is the speech engine ([speech.md](speech.md)).
- `./data` is mounted into the backend, so the database, checkpoints, audio and the word list stay on the host. While the stack is up, use the CLI inside the container (`docker compose exec backend digest ...`), not on the host: the run lock does not work across the two (D28).
- On first start the backend downloads and imports the pinned Wikinews dump, the SCP dataset and JMdict if they are missing, and the Today screen shows that progress. The JLPT word list is added by hand (D5, [level.md](level.md)).

## Scheduling
Off for now (`app.schedule: false` in `config.yaml`): the learner starts and resumes lessons from the Today screen or the CLI. What it still lacks is in [scheduler](../features/scheduler.md). The rest of this paragraph describes the scheduler when it is on. The computer may be asleep at any fixed time. So: when the app starts, and then hourly, create today's lesson if it is missing: start a run when today has none, and resume an interrupted run, or one paused at a limit once that limit has reset, also from an earlier day. A resumed run becomes the lesson of the day it is resumed. A failed run is left for the learner to retry from the Today screen, so a broken article or an outage does not use up the day's requests. Also provide a command, `digest run --date YYYY-MM-DD --source wikinews` (or `scp_jp`, `tadoku`). A lock prevents duplicate runs.

## Langfuse

- Langfuse is optional and not part of this repo (D28). Point `LANGFUSE_BASE_URL` at your own server or at Langfuse Cloud, and set that server's keys. Without keys, tracing is off and everything else works. For a server on the host, the app inside Compose also needs `LANGFUSE_DOCKER_URL=http://host.docker.internal:3100`; trace links keep `LANGFUSE_BASE_URL`.
- One trace per lesson run, named `daily-lesson`, with one span per node. Tags: source, target level, model per step, profile, prompt version. Each generation has its cost.
- Coach calls are separate traces, linked to the lesson id.
- Prompts in `prompts/`, in Git, are the source of truth.
- Scores: `level_pass`, `vocab_coverage`, `length_ratio`, `fidelity_pass`, `drafts_used`, and `learner_rating` if the learner rates the lesson. The rating is for evaluation and quality only. It is stored locally, so it is kept when Langfuse is off.
- Flush before short-lived commands exit.

## Testing

- Unit tests for adapters (saved HTML and wikitext fixtures), grader, length rules, licence rules and budget counter (per-model limits, spending limit, Pacific-midnight reset, refused unknown model).
- Factory tests: each step and profile builds the right client with retries off and no sampling parameters.
- Graph tests with a fake LLM for every branch: pass first time, retry then pass, level failure, fidelity failure, quota pause, N1 and Tadoku paths.
- Tests make no real LLM or website calls. There is no CI: the checks are run by hand before a commit.

## Repository

- Code licence: PolyForm Noncommercial 1.0.0 (D15). State clearly that it does not cover lesson content or data.
- Each sample lesson states its source, author, URL, licence and the changes made. SCP samples are CC BY-SA 4.0 (D30).
- `.gitignore` covers `.env`, the database, source archives, downloads and generated audio.
- One function will control every export and sample of article or lesson text, based on the licence fields. It is built with the samples ([release](../features/release.md)), since nothing exports text before that. The CSV of saved words is outside it ([api-data.md](api-data.md)).

## Decisions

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

- While the stack is up, use the CLI only inside the container. The file lock does not hold between a container and the host (checked on Docker Desktop for Mac), and SQLite's own locks are file locks too.
- Langfuse is optional and not in Compose: self-hosting it takes six services. The app takes the address and keys of any server. In the container `localhost` is not the host, so traces go to `LANGFUSE_DOCKER_URL`, while links in the browser keep `LANGFUSE_BASE_URL`.
- TypeScript 6, not 7, until `typescript-eslint` supports 7.
- pnpm, not npm: it blocks undeclared imports and install scripts, and rejects versions published less than 24 hours ago. The last one can fail an install right after a release.

### D42. SQLite without WAL

Both databases use `journal_mode=DELETE`. In WAL mode, processes in the container lost rows of each other.

- On a Docker Desktop for Mac bind mount, file locks fail on a file that several processes create at the same moment: two of six got the same exclusive lock, in 200 of 200 tries. Files that already exist are fine, and so is the container's own file system (checked 2026-12-23).
- WAL keeps its write lock in the `-shm` file. SQLite deletes it with the last connection and creates it again with the next, so processes that start together could both write. With 6 processes, the reservations of [llm.md](llm.md) lost rows in 25 of 25 rounds, and some processes crashed. `DELETE` locks the database file itself, which exists already: no row was lost, also with writers killed halfway.
- LangGraph's `SqliteSaver` turns WAL on and has no option for it. `connect_checkpoints` makes SQLite ignore that pragma, so open `checkpoints.sqlite` only through it.
- Without WAL, a transaction larger than the page cache locks out readers until it ends. Imports therefore keep their changes in memory until the commit (`cache_spill=OFF`), about 200 MB in a test with 150 MB of text.
- Not chosen: a Docker volume, because the data would leave `./data`, and the SQLite 3.46.1 of the image has a rare WAL bug (fixed in 3.51.3). A file lock around reservations does not help: opening the database and all other writes stay unprotected.
- An older database is converted when it is opened. That needs it to be open nowhere else, or it fails with "database is locked".

### D15. Code licence

PolyForm Noncommercial 1.0.0. It covers the code only, not lesson content or data.
