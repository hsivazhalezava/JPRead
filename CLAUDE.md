# CLAUDE.md

Japanese Daily Digest: a local app that turns one openly licensed Japanese text a day into a lesson at the learner's JLPT level. For personal use.

- `docs/SPEC.md` is the build spec. Work one milestone at a time, stop after each and show the acceptance criteria passing.
- `docs/decisions.md` records verified facts and owner decisions. Where it is newer than the spec, check which one is current. Items marked **VERIFY** get checked before building on them, and the result goes there.
- Check current official docs for LangGraph, Langfuse, the Gemini SDK and VOICEVOX before coding against them.

## State

M1 and M2 are built: Wikinews import and curator -> split -> simplifier <-> guardrail (facts, code) + grader <-> fidelity (model) -> translator -> annotate (furigana, glossary) -> speech -> finalize, run from the CLI. Lessons are saved in the `lessons` table. No API, frontend, SCP or Tadoku yet, though the spec describes them. `docker-compose.yml` has only VOICEVOX so far.

## Commands

Run from `backend/` (Python 3.15, uv; do not fall back to an older Python).

```sh
uv run pytest
uv run ruff check .
uv run ruff format --check .

uv run digest import wikinews      # downloads the pinned dump once
uv run digest wordlist fetch       # JMdict, needed before a run
uv run digest run --source wikinews
uv run digest run --resume <run id>
uv run digest show <run id> --drafts
uv run digest speech <lesson id>    # missing audio, or after editing data/readings.yaml
uv run digest budget
```

VOICEVOX: `docker compose up -d` from the repo root (port 50021). Without it lessons are saved without audio.

Local Langfuse (optional): `docker compose up -d` from `langfuse/`, UI on port 3100. Secrets are in `langfuse/.env`.

## Overall Conventions
- Do not override linter or formatter rules unless requested specifically
- Use common characters for our english strings, do not use obscure or japanese ones unless needed
- Every LLM request goes through `llm/caller.py`, which reserves budget and records it in `llm_calls`. SDK retries stay off.
- Provider code lives only in `llm/factory.py`. Gemini is the only provider. No `temperature`, `top_p` or `top_k`.
- Never switch model or provider automatically.
- Graph state is plain JSON, not Pydantic objects, so old checkpoints still resume.
- Code is synchronous on purpose (D10).
- Prompts are in `prompts/`. Bump `version:` when you change one; it tags the traces. A new delimiter tag for untrusted text must be added to `_DELIMITER_TAGS` in `digest/prompts.py`.
- The app must work with no Langfuse keys, for development use current langfuse server
- There are no DB migrations. `db.py` uses `CREATE TABLE IF NOT EXISTS`, so a changed column does not reach an existing `data/digest.sqlite`.
- Licences: skip items whose licence or author can't be determined. Do not commit dumps, JMdict, Tadoku files, the JLPT word list, audio or databases. `data/jlpt/README.md` says where to get the word list.

## Coding Conventions for backend

- Type hints on all function signatures — parameters and return types
- Use `from __future__ import annotations` at the top of every module that has type annotations
- Pydantic models for all API input/output — never pass raw dicts across boundaries
- Use `pathlib.Path` instead of `os.path`
- f-strings for string formatting (no .format() or % formatting)
- Docstrings on public functions using Google style

```python
def get_item(item_id: int, db: Session) -> Item:
    """Fetch a single item by ID.

    Args:
        item_id: The item's primary key.
        db: Database session.

    Returns:
        The matching Item.

    Raises:
        NotFoundError: If no item matches the ID.
    """
```

## LLM calls cost real quota

`digest run` calls the Gemini free tier. The main model allows 20 requests a day. `config.yaml` stays on `mode: dev` (both roles on Flash-Lite) until M2 is stable. Use the fake client in `tests/conftest.py` for tests; tests must make no real LLM or website calls and never read `.env`.
