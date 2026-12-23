# Own grammar list

Goal: the learner can supply a list of grammar patterns with levels, which code uses in place of the model's grammar check. The result is the same every time, and each draft needs one request less.
Areas: [level](../areas/level.md), [pipeline](../areas/pipeline.md), [llm](../areas/llm.md).

Optional: without a list the app works as before. On hold until the owner has a finished list, and after [grammar notes](grammar-notes.md), which brings the allowance of 2 patterns.

## Behaviour

- The list is `data/grammar/grammar.csv`, not in Git, like the JLPT word list. It has the pattern, the forms to search for and a level. Code finds the patterns in a draft, and the list decides their level.
- `llm.grammar` in `config.yaml` (`LLM_GRAMMAR` in `.env`) turns the model's grammar check on or off. It is on by default, since a strong model may do better than a list.
  - On: the model checks grammar, as now. A list is not used.
  - Off: the list is used. The model's warnings about hard words and its estimate of the level are then missing. Neither can fail a draft.
  - Off and no list: grammar is not checked. The app says so at the start of a run, and in "How it was made".
- The allowance of patterns from the next level, known grammar and the notes for these patterns work as with the model's check.
- A form can have meanings of different levels, such as によって. The level check counts the easiest one, so it never sends a draft back by mistake. The list therefore has the easier meanings too.
- For such a form, the translator gets the sentence, the form and short meanings to choose from, in its normal request. Code takes the level from the list, checks that the answer is one of the choices, and asks for a note only if that meaning is above the target.

## Steps

- [ ] 1. Loader, format in `data/grammar/README.md`, and the matcher, tried on the stored drafts without LLM requests. Tests use a made-up list
- [ ] 2. The setting `llm.grammar`, the list in the level check, and the messages when there is no list
- [ ] 3. Forms with several meanings: the choice in the translator's request

## Acceptance criteria

- [ ] A test: a conjugated form of a listed pattern is found
- [ ] A test: a form with an easy and a hard meaning counts as the easy one
- [ ] Tests: with `llm.grammar` off a draft is checked without a model request, also when there is no list
- [ ] The owner has read the matches in the stored drafts, and none is wrong
- [ ] The owner has read a new lesson made with the list. The translator prompt has no evaluation set (D41)
