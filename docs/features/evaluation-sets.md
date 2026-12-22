# Evaluation sets

Goal: every prompt and the level grader can be measured, and every set has a current report.
Areas: [evaluation](../areas/evaluation.md), [pipeline](../areas/pipeline.md), [level](../areas/level.md).

Evaluations use real quota. The owner runs them.

## Sets to build

| Set | Size | Checks |
|---|---|---|
| Level | 30 short texts labelled N4-N1 by the owner | Grader's exact and within-one-level agreement |
| End to end | 10 articles (5 Wikinews, 5 SCP) | Pass rate, drafts used, length ratio, cost, time |
| Pasted texts | To be decided | `simplifier_paste.md` (D36) |
| Content check | To be decided | `content_check.md`: topics found, false alarms (D38) |
| Translator | To be decided | `translator.md` (D41) |
| Grammar check | To be decided | `grammar_check.md` (D41): patterns above the target found, false alarms, and the level it gives them. Needed first, for [grammar notes](grammar-notes.md) |

## Baselines and reports

- [ ] Coach: has a report but no baseline
- [ ] Fidelity: the baseline is for prompt version 3, the prompt is at version 5. The last run of version 5 had the same score.
- [ ] Simplifier, SCP: the baseline is for prompt version 1, the prompt is at version 3, accepted by the owner (D30)

## Acceptance criteria

- [ ] Every set in the table has run and has a report and a baseline for the current prompt version

## Open questions

- How to score a translation in code. There is no LLM judge (D32).
- Which sets to build after the grammar check.
