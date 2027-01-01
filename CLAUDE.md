# CLAUDE.md

Japanese Daily Digest: a local app that turns one openly licensed Japanese text a day into a lesson at the learner's JLPT level. For personal use.

- `docs/README.md` is the index: read it first, then only the files the work touches. `docs/ROADMAP.md` lists the open work, `docs/features/` has a file per planned feature, and `docs/areas/` says how each part works now and why (the D entries).
- Work on one feature at a time, one step at a time. Stop after each step, and show the acceptance criteria passing at the end. When a feature is done, move its lasting facts to `docs/areas/`, then delete its file and its roadmap line.
- Keep each fact in one place. Check an assumption before building on it, and record the result in the area file.
- Check current official docs for LangGraph, Langfuse, VOICEVOX and the LLM provider in use before coding against them.

## State

Everything in `docs/areas/` is built. The pipeline: Wikinews import and curator -> content check (D38) -> split -> simplifier <-> guardrail (facts, code) + grader <-> fidelity (model) -> translator -> annotate (furigana, glossary) -> speech -> finalize, run from the CLI or the API (`digest/api/`, D26). Lessons are saved in the `lessons` table. Tadoku books take a path of their own, pick_book -> package, with no model, word data or speech (D29). SCP lessons (`digest/sources/scp_jp.py`, from a Hugging Face dataset, never from Wikidot, D30) have their own curator and simplifier prompts (`prompts/*_scp.md`). The learning loop is outside the graph: coach (`digest/coach.py`, with a prompt injection guardrail in `digest/llm/guard.py`, D35), saved words, progress and rating. Pasted texts are the source `paste` (D36). Evals are in `digest/evals/` (D31, D32). `docker-compose.yml` runs the frontend, backend and VOICEVOX.

## Commands

Run from `backend/` (Python 3.15, uv; do not fall back to an older Python).

```sh
uv run pytest
uv run ruff check .
uv run ruff format --check .

uv run digest import wikinews      # downloads the pinned dump once
uv run digest import scp           # downloads the pinned SCP-JP dataset once
uv run digest wordlist fetch       # JMdict, needed before a run
uv run digest run --source wikinews
uv run digest run --source scp_jp   # the curator picks one of a few short unread stories
uv run digest run --source tadoku   # next unread book from tadoku.org, no LLM calls
uv run digest run --source paste    # the text pasted last in the app
uv run digest run --resume <run id>
uv run digest run --remake <lesson id> --level N2 --profile main   # both options can be left out
uv run digest show <run id> --drafts
uv run digest speech <lesson id>    # missing audio, or after editing data/readings.yaml
uv run digest sync --dry-run        # words of saved lessons, after a change to the tokens or word list; no LLM
uv run digest forms                 # names the word forms in the saved lessons; no LLM
uv run digest forms "<sentence>"    # the same for one sentence, without reading the lessons
uv run digest budget
uv run digest eval --set fidelity   # or --set simplifier, simplifier_scp, coach; the default model of lite unless --model names another; docs/areas/evaluation.md
uv run digest serve                 # API on 127.0.0.1:8000; schedule is opt-in (config.yaml app)
```

Whole app: `docker compose up -d --build` from the repo root, on 127.0.0.1:8080. While it is up, do not run the CLI or `digest serve` on the host; use `docker compose exec backend digest ...` (D28).

Development: `docker compose up -d voicevox` (port 50021; without it lessons are saved without audio), `uv run digest serve` from `backend/` and `pnpm dev` from `frontend/`, on 127.0.0.1:3000.

Langfuse is optional and not part of the repo: set the address and keys of your own server in `.env`.

## Overall Conventions
- Use common characters for our english strings, do not use obscure or japanese ones unless needed
- Every LLM request goes through `llm/caller.py`, which reserves budget and records it in `llm_calls`. SDK retries stay off.
- Features, plans, code and comments do not depend on a particular model and do not name one. Models, prices, limits and the model of each step are in `config.yaml` under `llm`, and `data/config.local.yaml`, not in Git, is merged over it (D41). The models of `lite` are for development only, so do not design around their limits or quirks.
- Provider code lives only in `llm/factory.py` (D31). No `temperature`, `top_p` or `top_k`.
- Never switch model or provider automatically. The one exception is the grammar check of `lite`, which has a `fallback` (D41).
- Graph state is plain JSON, not Pydantic objects, so old checkpoints still resume.
- Code is synchronous on purpose
- When updating `sudachipy`, compare `inputTextPlugin` in its `resources/sudachi.json` with `_INPUT_PLUGINS` in `digest/grading/tokeniser.py`. Our list replaces the default one, so a new or changed default plugin does not reach us by itself. Only `IgnoreYomiganaPlugin` is left out on purpose.
- Prompts are in `prompts/`. Bump `version:` when you change one; it tags the traces. A new delimiter tag for untrusted text must be added to `_DELIMITER_TAGS` in `digest/prompts.py`.
- Never start `digest eval` on your own, also not in Docker, a script or a subagent. The owner runs it, or asks for it in the conversation. `.claude/settings.json` makes Claude Code ask first.
- A prompt change is accepted only after its evaluation set was compared with the baseline in `evals/baselines/`. Say which set is needed and leave the run to the owner.
- The app must work with no Langfuse keys, for development use current langfuse server
- There are no DB migrations. `db.py` uses `CREATE TABLE IF NOT EXISTS`, so a changed column does not reach an existing `data/digest.sqlite`.
- Licences: skip items whose licence or author can't be determined. Do not commit dumps, JMdict, Tadoku files, the JLPT word list, audio or databases. `data/jlpt/README.md` describes the word list.
- Do not commit or stage the changes unless requested specifically.


## LLM calls cost real quota

`digest run` calls a real LLM API, with daily request limits. `config.yaml` stays on `profile: lite` until the owner turns billing on. `lite` uses `API_KEY_FREE` and `main` uses `API_KEY_PAID` or `API_KEY_PAID_COMPATIBLE`, never the other one. `profile: main` costs real money, up to the monthly limit in Settings (D41). Use the fake client in `tests/conftest.py` for tests; tests must make no real LLM or website calls and never read `.env`.
