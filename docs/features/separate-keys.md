# Separate keys for lite and main

Goal: development runs on a free Gemini key, and only `main` can spend money.
Areas: [llm](../areas/llm.md), [evaluation](../areas/evaluation.md).

## Behaviour

- `lite` uses `API_KEY_FREE`, from a Google project without billing. `main` uses `API_KEY_PAID`, from a project with billing, for all its steps, also those on Flash-Lite.
- If the key of the current profile is missing, the app says which one. It never uses the other key instead.
- `digest eval` takes the key by model, whichever profile is set: a model of `lite` uses the free key and costs nothing, any other uses the paid key and counts towards the monthly limit. Before, `--model neon` was not counted while the profile was `lite`.
- Daily request limits stay per model. Flash-Lite requests of `main` use up the local limit of `lite` too, which only errs on the strict side.

## Steps

- [x] 1. Key by profile in the settings and the client, evaluations, `.env.example`, tests
- [x] 2. README, `config.yaml` comments, area files (D41), `CLAUDE.md`

## Acceptance criteria

- [x] A test: each profile builds its clients with its own key
- [x] A test: each profile is refused without its own key, also when the other one is set
- [x] A test: an evaluation of Flash-Lite uses the free key and one of another model the paid key, with either profile, and only the second has a price
- [x] The owner has made one lesson with `lite` on the free key
