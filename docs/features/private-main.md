# Private texts use main

Goal: a private text is sent only to the models of `main`, whatever profile is active, so that it never reaches a free tier.
Areas: [llm](../areas/llm.md) (D41), [sources](../areas/sources.md) (D36), [pipeline](../areas/pipeline.md) (coach), [ui](../areas/ui.md), [app](../areas/app.md) (Scheduling).

## Behaviour

**Which texts**
- The rule belongs to the source, not to the single text. Pasted text is the only private source now. A new source with texts that have no open licence is marked private in the same place, and gets everything below without code of its own.
- Texts of other sources follow `profile`, as now.

**Which requests**
- Every step of the run, from the content check to the translator, and the coach. A coach request sends sentences of the lesson, so it follows the source of the lesson, also for lessons that `lite` made earlier.
- `LLM_PROFILE=lite` does not change this.
- The profile is chosen from the source before the first request, and stays the same for the whole run. It is not a switch during a lesson, which D41 rules out.

**If main cannot be used**
- `main` is not set up, or its key is missing: the run is refused before anything is sent, with a message that says what is missing. It never falls back to `lite`.
- The paste form says so and cannot be sent. A text that was pasted before stays, and can be used once `main` is set up. A text that already has a lesson can still be read, but the coach is not available for it.
- Lessons from other sources are not affected. The other way round, private texts need only the key of `main`.

**Money**
- These requests cost money and count towards the monthly limit, also while `lite` is active. At the limit the run pauses as `paused_spending`. Lessons from open sources go on with `lite`.
- The paste form says that the lesson uses the paid models and names them.

**Unfinished runs**
- A run of a pasted text that was started with `lite` cannot be resumed, because a run never mixes models. A new run takes the same text from the beginning.
- For every source, a run is resumed only with the profile it was started with, also if both profiles use the same models. Comparing the models alone would let a lesson mix free and paid requests.

**Request limits**
- Requests are counted per model and profile, because the keys of the two profiles belong to different projects. A private lesson does not use up the requests of `lite`.

**What the app cannot check**
- Whether the provider of `main` uses requests for training. The learner has to turn that off in the provider's account, and avoid models with other terms, such as previews. The setup instructions for `main` say this.
- Langfuse gets private texts too if it is on, so it has to be the learner's own server. This is as now.

Evaluations do not change: they have no private texts.

Lessons are made by hand for now. When the [scheduler](scheduler.md) is built, it may continue a longer pasted text by itself with `main`: the learner started the text, and the monthly limit applies.

## How

- `is_private(source)` stands next to `needs_llm` in `runner.py`. `Settings.for_source(source)` would make `config.py` depend on sources, so the settings get a plain `with_profile(profile)`, and one function in the runner puts the two together. It raises `ConfigError` if `main` is not set up.
- With the settings replaced as a whole, the key, prices, limits, stored `mode`, "Lite" label and trace tags follow without changes.
- Places that use the settings of a run or its models: `run_lesson`, `can_continue_with`, `RunManager.start` (it checks the key and stores the run before the thread starts), `_check_models` in the CLI, and the coach route.
- The client factory of the coach (`AppContext.client`) gets the settings as well as the model. With the model alone it would use the key of the active profile.
- `/api/status` has one `llm_ready` for the active profile. It needs the same for private texts, for the paste form and for Today when the source is Pasted text.
- Settings shows the models of the active profile only, and calls others "not used in this profile". With `lite` active, those of `main` are used for private texts and have to say so. The same goes for `digest budget`. Both count only the requests of the active profile.

## Steps

- [ ] 1. Runs and coach: choose the profile from the source, in the runner, the server, the CLI and the coach. Refuse without `main`. Count requests per profile
- [ ] 2. The status for private texts
- [ ] 3. Paste form, Today, translation box, Settings and `digest budget`. The texts about the free tier in the form, the README and `config.yaml`
- [ ] 4. Docs: a decision of its own in [llm](../areas/llm.md), D36, and the rule in `CLAUDE.md`

## Acceptance criteria

- [ ] A test: with `lite` active, a run of a pasted text sends every request to the models of `main` with the key of `main`, and none to those of `lite`
- [ ] The same test with `LLM_PROFILE=lite`
- [ ] A test: with `lite` active, a Wikinews run still uses `lite`
- [ ] A test: without `main`, or without its key, a pasted text sends no request, starts no run and stays available. A Wikinews lesson can still be made
- [ ] A test: without the key of `lite`, a pasted text still becomes a lesson
- [ ] A test: the coach uses `main` for a lesson from a pasted text, also one that `lite` made, with the key of `main`. For a Wikinews lesson it uses `lite`
- [ ] A test: without `main`, or without its key, the coach sends nothing for a lesson from a pasted text, and says what is missing
- [ ] A test: the cost counts towards the monthly limit, and at the limit the run pauses. A Wikinews run with `lite` still goes on
- [ ] A test: a paused run of a pasted text can be resumed while `lite` is active, but not if it was started with `lite`, also if both profiles use the same models
- [ ] A test: requests of one profile do not count towards the daily and per-minute limits of the other
- [ ] A test: every source says whether it is private, so a new one cannot be forgotten
- [ ] Tests: the paste form names the paid models, and says what is missing if `main` is not set up
- [ ] Made by the owner: a real pasted text with `lite` active. "How it was made" shows only models of `main`

## Open questions

- For when the scheduler is built: its file says that at the spending limit only a Tadoku book can be made. With `lite` active and only private texts on `main`, open sources can still be made too. To be corrected there.
