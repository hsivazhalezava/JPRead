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
| Curator | To be decided | `curator.md` and `curator_scp.md`: a suitable text is chosen, an unsuitable one is not |
| Grammar check | To be decided | `grammar_check.md` (D41): patterns above the target found, false alarms, and the level it gives them. For the [grammar notes](../areas/pipeline.md) (D43) |

## Baselines and reports

- [ ] Fidelity: the baseline is for prompt version 3, the prompt is at version 7. Version 6 had a full score, from one attempt per case.
- [ ] Simplifier: the baseline is for prompt version 8 with older grading rules, the prompt is at version 10. Versions 9 and 10 are the same for an evaluation: 10 only adds a section on known words, which evaluations never have.
- [ ] Simplifier, SCP: the baseline is for prompt version 1, the prompt is at version 5, which is the same as 4 for an evaluation. Version 3 was accepted by the owner (D30).
- [ ] Simplifier and Simplifier, SCP on the `main` profile: neither has been run on a paid model (D41).
- [ ] Simplifier: 7 of its cases were replaced, so it needs a new baseline.

## Better cases

- [ ] **Sets do not share articles.** Prompts tuned on one set were measured on the same texts in another. Fidelity keeps its articles, because the owner has confirmed its pairs. Several cases of one set can share an article. A test checks that no source URL is in two sets.
  - [x] Simplifier: 7 articles replaced, each by one of the same level and difficulty
  - [ ] Coach: all 7 articles are also in fidelity, so replace all 15 cases. Keep the mix (5 close, 3 loose, 5 with a meaning error, 2 other tasks), but make them harder. The owner reviews them. Then add coach to the test.
- [ ] **Harder cases.** Fidelity and coach have full scores, so they can show that a prompt got worse, but not that it got better.
- [ ] **Key facts in the simplifier sets.** A draft can pass with easy words and correct numbers but without the main news. Each case lists two or three facts that the draft must keep, matched in code. Only numbers, dates and names, because other facts can be reworded. After the coach cases.
- [ ] **Stories in the fidelity set.** It has only news, but the prompt has rules of its own for SCP. They are `STORY_RULES` in `digest/graph/nodes/fidelity.py`: move them to `prompts/` first, so that a change to them gets a new prompt version.
- [ ] **Major and minor.** Score the severity of a fidelity issue, because only a major one fails a draft (D34).

## Acceptance criteria

- [ ] Every set in the table has run and has a report and a baseline for the current prompt version
- [ ] No article is in two sets, and a test checks it

## Open questions

- How to score a translation in code. There is no LLM judge (D32).
- Which sets to build first.
