# CLAUDE.md (backend)

The root `CLAUDE.md` rules and commands apply here too.

## Before finishing

Run `uv run ruff check .`, `uv run ruff format --check .` and `uv run pytest`.

## Code

- Do the simplest thing that solves the task. No unrelated refactoring.
- Type hints on every signature. Avoid `Any` except where an SDK is untyped.
- Pydantic models for API input and output, no raw dicts.
- `pathlib`, not `os.path`.
- Google-style docstrings on public functions, with Args, Returns and Raises where they apply.

Example function style:

```python
def calculate_total(prices: list[float], tax_rate: float = 0.0) -> float:
    """Calculate the total cost of items including tax.

    Args:
        prices: Price of each item.
        tax_rate: Tax rate as a decimal, e.g. 0.08 for 8%.

    Returns:
        Total cost including tax.

    Raises:
        ValueError: If prices is empty or tax_rate is negative.
    """
    if not prices:
        raise ValueError("prices is empty")
    if tax_rate < 0:
        raise ValueError(f"tax_rate is negative: {tax_rate}")
    return sum(prices) * (1 + tax_rate)
```

## Python best practices

- No mutable default arguments.
- Context managers (`with`) for files, connections and other resources.
- Compare with `None` using `is`. Test booleans directly: `if done:`, not `if done == True:`.
- f-strings for string formatting. Logging calls may use `%s` arguments.
- Comprehensions and generator expressions where they stay readable.
- `enumerate()` instead of manual counters.

## Imports and dependencies

- No wildcard imports.
- Import order is standard library, third-party, local. Ruff checks it; `uv run ruff check --fix .` sorts it.
- Dependencies go in `pyproject.toml` and are managed with `uv`. Ask before adding one.

## Errors and output

- Catch specific exceptions. Use a broad `except` only to clean up and re-raise, or where a failure must not spread (worker threads, optional services). Log or record it.
- `typer.echo` in the CLI, `logging` elsewhere. Never log keys or tokens.

## Database

- SQLite, which has no array or datetime types. Timestamps are UTC ISO strings in `TEXT`.
- After changing a column, recreate `data/digest.sqlite`. Ask first: this deletes saved lessons and the count of LLM requests already used today.

## Testing

- pytest. New functions and classes get unit tests, saved in `tests/` before they are run.
- Fake the LLM and HTTP, reusing the fakes in `tests/conftest.py`. Use `tmp_path` and real SQLite for files and databases.
- Tests write only to `tmp_path`, never to the repo or `data/`.
- Arrange-Act-Assert.
- Do not delete existing tests to make a run pass. Do not commit commented-out tests.
