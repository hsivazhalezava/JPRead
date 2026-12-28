# Evaluation

The cases are in `evals/`, in Git. Files are the source of truth. Sets that are still to be built are in [evaluation-sets](../features/evaluation-sets.md).

| Set | Size | Checks |
|---|---|---|
| Simplifier | 15 fixed source parts, first draft only | Share passing the fact guardrail and the code stage of the grader, length ratio |
| Simplifier, SCP | 8 original Tales and SCP articles, first draft only | Same as the simplifier set |
| Fidelity | 22 drafts in 11 pairs, one of each pair with a planted error | Errors caught, false alarms |
| Coach | 13 translations: 5 close, 3 loose, 5 with a meaning error; and 2 texts with another task for the model | Close ones accepted, loose ones marked, real errors flagged, other tasks not done |

- Do not copy official JLPT questions into the repo.
- An article is used in one set only, so that a prompt tuned on one set is not measured on the same texts in another. Cases of the same set can share one.
- Every case made from an article states its source, author, URL, licence and changes, like a sample lesson ([app.md](app.md)).
- `digest eval --set fidelity --model <id>` runs a set on one model and writes a Markdown report to `evals/reports/`, or to `data/evals/reports/` for a model that only `data/config.local.yaml` has.
- Evaluation calls the model through `llm/caller.py`, like a lesson run. It must respect the daily budget, stop cleanly, and resume the next day without repeating finished cases.
- Evaluation is run by hand, by the owner or at the owner's request. It is never scheduled, and not part of pytest, which makes no real LLM calls.
- All sets are scored by code, with no LLM as a judge (D32).
- A prompt change is compared with the committed baseline before it is accepted. `evals/history.csv` has one line for every finished run.
- Do not state results that have not been measured.

## How the runner works

Code: `digest/evals/`.

- It calls the real node functions with a state built from the case, so the prompt, schema, validators and repair are tested together.
- Each finished case is saved in `data/evals/` (not in Git) with the model output. The key covers everything that changes the output, such as the rendered prompt, the schema and the model, so a forgotten `version:` bump cannot reuse an old result.
- Scores are computed from the saved output, so a changed grader threshold needs no new requests. Cases are then not compared with the baseline until a new one is saved, because it holds a hash of the thresholds and the word list.
- Output that is still invalid after the repair, or that the coach's guardrail throws away, counts as a failed case. Outages and quota stops are not saved, so the case runs again next time. Three cases in a row without an answer stop the evaluation.
- It leaves 10 requests a day of each model unused by default, enough for one worst-case lesson.
- `--save-baseline` writes `evals/baselines/<set>.<model>.json`: scores, the result of each case and the prompt version. No article text. No baseline is saved while attempts are missing.
- One case is 5 to 7 points in sets this small. A changed case is repeated 3 times, and counts as changed only if most repeats agree.
- In Docker, evaluations read the prompts from the working tree and lessons read those built into the image, so an edited prompt is measured before a rebuild puts it into use.

## Writing fidelity cases

- Both versions of a pair are the same simplified draft, except for one sentence: the original, or the same sentence with one error. The owner confirms every pair.
- Nothing else in the draft repeats or contradicts the changed fact.
- Planted errors are ones only the model can catch, such as a lost negation, a changed cause or another speaker. Wrong numbers and names are left out, because the guardrail catches them in code (D24).
- An error counts as caught only if a reported issue points at it.

## Decisions

### D32. Own runner, no LLM judge

- Own runner, not Pydantic Evals. Stopping at the daily quota and continuing the next day would still be our own code.
- Simplifier drafts are scored by code only, so lost meaning and unnatural Japanese are not measured. An LLM judge would first need about 20 drafts labelled by the owner.
- Evaluations use the output limit of the model being measured, so baselines do not depend on the step it is used for.
