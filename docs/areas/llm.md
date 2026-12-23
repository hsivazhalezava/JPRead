# LLM configuration, limits and spending

## Models, steps and profiles

Everything is under `llm` in `config.yaml` (D41):

- `models`: each model by a short name, with its provider, model id, price, output limit, accepted thinking levels and request limits.
- `profiles`: which model each step uses, and optionally its thinking level. The steps are `curator`, `content_check`, `simplifier`, `grammar_check`, `fidelity_check`, `translator` and `coach`. A step that is not listed uses the profile's `default`. The grammar check of `lite` also has a `fallback` (D41).
- `profile`: the profile in use. `LLM_PROFILE` in the environment overrides it.
- `lite` is the configured default. `main` is for paid models and is not in `config.yaml`: it is set up in the local file (below), and choosing it before that is an error. Each profile has its own key and never uses the other one (D41).
- To move to a new model version, change `model` under `models`, check its price and limits, and run the evaluations ([evaluation.md](evaluation.md)).
- `gemini` needs `API_KEY_FREE` for `lite` and `API_KEY_PAID` for `main`. `openai_compatible` is for `main` only (below).
- `data/config.local.yaml`, not in Git, is merged over `config.yaml`: mappings are merged, other values replaced. It is in `data/` because Docker mounts that directory.
- At startup the app rejects unknown steps, models and thinking levels, a model that does not belong to its provider, and a provider whose key is missing.
- The graph, prompts, retry rules and limits are the same in both profiles.
- A run stores the model of each step. It can be resumed only while the same models are configured, or were its fallback, so that one lesson never mixes them.
- Every `llm_calls` row and Langfuse trace records the profile. Lessons made with `lite` carry `generated_in_dev_mode = true` and a "Lite" label in the UI.
- `digest eval` ignores the configured profile. It uses Flash-Lite for every step unless `--model` names another, and every report names its model. A model of `lite` runs as `lite`, on the free key and not counted. Any other runs as `main`, on the paid key and counted. That includes Helium: the few free requests that `lite` has for the grammar check are for lessons.

### Setting up main

Add the models and the profile to `data/config.local.yaml`. A model with `provider: openai_compatible` and a `base_url` is called through the chat completions API that many providers share:

```yaml
llm:
  models:
    other:
      provider: openai_compatible
      base_url: https://llm.example.com/v1
      model: some-model
      price: {input: 1.00, output: 2.00}
      max_output_tokens: 16384
      thinking: [low, medium, high]
      rpd: 250
      rpm: 60
  profiles:
    main:
      default: {model: other, thinking: low}
      translator: {model: other, thinking: medium}
```

- The key is `API_KEY_PAID_COMPATIBLE`, so all such models have to be from one provider. `lite` refuses them, because it counts every request as free.
- The API must support strict `json_schema` output. The thinking level is sent as `reasoning_effort`.
- The schema is also added to the system prompt. The response format only constrains the output, and the field descriptions in the schema are instructions.
- A 429 does not say in a standard way which limit was hit, so it is retried 3 times and then pauses the run. No credit left (402) fails the run.
- A 200 without a completion, such as an HTML page or an error in the body, is retried like an outage. It counts as possibly billed.
- Evaluations of a model that only the local file has are written to `data/evals/`, not to `evals/`.

## Daily request limits

`rpd` and `rpm` in `config.yaml` cap requests **per model**, not per step (D1). `free` under a model has the limits for `lite`, where they differ: Helium has 20 requests a day and 5 a minute there.

- `MAX_DAILY_REQUESTS` in the environment overrides the daily limits of both profiles as JSON, for example `{"gemini-helium": 20}`.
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

## Monthly spending limit

`llm.budget.monthly_eur` limits what all requests of a calendar month (Pacific time) may cost together. Settings can change it, and the change applies to the next request.

- Before a request, the app reserves the most it can cost: its input, and every output token it may write. If that would pass the limit, the request is not sent and the run becomes `paused_spending`.
- After the answer, the real cost replaces the reservation. Thinking tokens count as output.
- A request that Google answered with an error costs nothing. One that got no answer, such as a timeout, keeps its reservation, because Google may bill it. A blocked prompt counts its input only.
- Requests of `main` are counted at list price. Those of `lite`, the development profile, are taken to be on the free tier: they cost nothing, and the limit does not stop them. Prices are in USD and the limit in EUR, at the fixed rate `usd_per_eur`.
- A run paused by the limit can continue in the next month, or at once after the limit is raised.

## Enforcement

- Record every attempted request in an `llm_calls` table, including failed ones and retries: time, model, provider, the model's short name (column `role`), profile (column `mode`), node, run id, outcome, token counts. The cost is in `llm_costs`.
- Before each call, count today's rows for that model and add up the month's costs. If a limit is reached, do not send the request: pause the run (below).
- Count before sending, inside one SQLite transaction, so two processes cannot both take the last request or the last of the money. This depends on the journal mode (D42, [app.md](app.md)).
- Turn off hidden client retries: `HttpRetryOptions(attempts=1)`. All retries go through our own code and are counted (D6).
- On a 5xx, timeout or connection error: retry twice, after 45 and 90 seconds. Retries count against the daily cap.
- Log the raw body of every 429 until its format is confirmed (D8).
- The coach answers a waiting learner, so its waits add up to at most 30 seconds: the request fails with a message, and trying again is up to the learner.
- On a per-minute limit (Gemini 429 with a per-minute quota id): wait for the suggested delay and retry, up to 3 times.
- On a daily limit (our counter, or a Gemini 429 with a per-day quota id): save a checkpoint, set `paused_quota`, show when the limit resets, and resume later. The spending limit does the same with `paused_spending`.
- Never switch provider or model automatically, except for the grammar check of `lite` (D41).
- Provider differences stay in one module, `llm/factory.py`. Send no sampling parameters (`temperature`, `top_p`, `top_k`) (D7).

**Privacy:** Google may use free-tier content to improve its products, but not content sent with billing. Check the same for any other provider before using it. State this in the README and beside the translation and paste boxes.

## Decisions

### D1, D2, D33. Request limits

- Requests are capped per model, not per step, because Google's limits are per model.
- Google publishes no free-tier numbers. The limits of Flash-Lite come from the owner's AI Studio page (2026-12-17). They are per project and can change: check again if 429s appear below them.

### D41. Profiles and the spending limit

- `main` has no models in Git: which paid ones to use depends on whose account pays. `lite` works as it is and stays the default.
- This replaced the main and lite roles, which tied the simplifier, translator and fidelity check to one model.
- `lite` checks grammar with Helium too, because Flash-Lite missed most patterns above the level: none above N3 in 34 stored drafts, although some had clear ones such as 〜に加え. The free key allows few Helium requests, so this step is the one exception to never switching models. A lesson that starts with fewer requests left than it can need (`max_drafts` + `max_repairs_per_run`, 5) uses the `fallback`, Flash-Lite. This is decided once, when the run is created, and stored with its models, so a resumed run keeps its model. If the requests run out during a lesson anyway, it pauses. Code refuses a `fallback` anywhere else.
- The free limits of Helium are the owner's figures and are approximate. The free key does accept it: of 17 grammar checks on 2026-12-23, 12 were answered and 5 got a 503. Retries after a 503 count against the 20, and are not part of the 5 a lesson needs to start with.
- Thinking levels are not measured yet, and the translator and grammar check have no evaluation set. In `main`, start with `medium` for the simplifier, translator and both checks. Raise a step to `high` only if evaluations show errors that it fixes, the fidelity check first.
- Prices were checked on 2026-12-22 on [Google's price page](https://ai.google.dev/gemini-api/docs/pricing). The cost of a `main` lesson is not measured.
- `max_output_tokens` includes thinking tokens and cuts the answer off. A request reserves all of it, so the last part of a month's limit can stay unused.
- The app counts by itself because Google's own spend cap can react about 10 minutes late. Set one in AI Studio too, as a second line.
- The count is meant to be too high rather than too low: no cache discount, and requests without an answer at their full reservation. A prompt that Gemini blocks has no candidates, so it counts its input only.
- The keys are separate so that development cannot spend money. They must come from two Google projects, and the free one must not be linked to a billing account. The app cannot check this: if it is linked, `lite` spends money that is not counted.
- Google's billing, checked on 2026-12-23 on [its billing page](https://aistudio.google.com/docs/billing): new accounts get Prepay, where credits are bought in advance, usually at least 5 USD, and expire after 12 months. At a balance of 0, all keys of all projects on that billing account stop with a 402, which fails the run instead of pausing it.
- Requests are counted per model, not per key, so requests of `main` also use up the local daily limits of `lite`, for Flash-Lite and Helium. This only errs on the strict side.
- Helium has a high cap of our own for paid use, 250 requests a day and 60 a minute, because a billed project has much higher limits. The spending limit is the one that matters.
- `llm_costs` and `run_models` are separate tables because there are no migrations. The columns `role` and `mode` in `llm_calls` kept their names, and now hold the model's short name and the profile.

### D12, D31. Providers

- Gemini is the default. One client covers every OpenAI-compatible API, over `httpx` and without an SDK, so another provider needs only configuration. Anything else goes in `llm/factory.py`. Claude support was removed during development to keep to the free tier.
- The app never switches model or provider by itself, with the one exception in D41.

### D6, D7. No hidden retries, no sampling parameters

- SDK retries are off, so that every attempt is counted against the daily cap. `HttpRetryOptions(attempts=1)` has to be set explicitly: without it, the async Gemini client still retries connection errors once.
- `temperature`, `top_p` and `top_k` are never sent. Current Claude models reject them, which matters if that provider comes back.

### D8. Telling per-minute and per-day 429s apart (open)

Gemini's docs do not show how a 429 names the quota that was hit. `classify_gemini_429` assumes the usual Google format, a `QuotaFailure` whose id contains `PerMinute` or `PerDay`. No real 429 has been recorded yet (2026-12-19).

- Until one is, a 429 that remains after 3 retries counts as the daily limit and pauses the run. If in doubt, the app pauses.
- The body is stored in `llm_calls.error`. When the first one appears, check the function against it, save the redacted body as a test fixture and close this entry.
