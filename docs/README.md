# Docs

Japanese Daily Digest: a local app that prepares one Japanese lesson a day from openly licensed text. It adapts the text to the learner's JLPT level, adds audio, and trains listening, reading and translation. It is for one learner, between N4 and N3 and aiming for N2, and it is also a public portfolio repo.

Out of scope: user accounts, mobile app, pronunciation scoring, cloud deployment, arbitrary web scraping.

## Where to look

| File | What it has | Read it when |
|---|---|---|
| [ROADMAP.md](ROADMAP.md) | All open work, in order | Choosing or continuing work |
| [features/](features/) | One file per planned feature | Working on that feature |
| [areas/](areas/) | How the app works now, then why (the D entries) | The work touches that area |
| [design/HANDOFF.md](design/HANDOFF.md) | The visual design | Changing a screen |

Read only the area files that the work touches:

| Area | Contents | Decisions |
|---|---|---|
| [sources](areas/sources.md) | Wikinews, SCP, Tadoku, pasted text, licences of the texts, topics left out | D3, D4, D29, D30, D36, D38 |
| [level](areas/level.md) | Length, parts, level grader, JLPT word list, JMdict and glossary, word forms | D5, D13, D14, D17, D18, D19, D20, D23, D37, D44, D46 |
| [pipeline](areas/pipeline.md) | Graph, retries, remakes, fact and fidelity checks, untrusted text, grammar notes, coach | D21, D24, D34, D35, D43 |
| [llm](areas/llm.md) | Models, profiles, request and spending limits, errors | D1, D2, D6, D7, D8, D12, D31, D33, D41 |
| [speech](areas/speech.md) | VOICEVOX, readings | D22, D45 |
| [api-data](areas/api-data.md) | Endpoints, tables, saved words | |
| [ui](areas/ui.md) | Screens, learning flow, design rules | D16, D25, D27, D39, D40 |
| [app](areas/app.md) | Running, Docker, scheduler, Langfuse, tests, repository, code licence | D9, D10, D11, D15, D26, D28, D42 |
| [evaluation](areas/evaluation.md) | Evaluation sets, runner, baselines | D32 |

## Working on a feature

1. Take the feature from the roadmap. If it has no file in `features/`, write one first and let the owner confirm it.
2. Work one step at a time. Stop after each step for review, and tick its box.
3. When it is done, show the acceptance criteria passing. Then move the facts that last to the area files, delete the feature file and take the line out of the roadmap. History is in Git.

A feature file has these parts, and leaves out the ones it does not need:

```markdown
# Name

Goal: what it is for, in one or two sentences.
Areas: links to the area files it touches.

## Behaviour
## Steps
## Acceptance criteria
## Open questions
```

## Writing area files

- Each fact has one place. Link to it from elsewhere.
- Leave out what the code or `config.yaml` already says, unless the reason is not obvious.
- When a decision changes, rewrite its entry. Do not keep the old version beside it.
- Code and docs refer to decisions by number, so numbers are never reused. The next free one is D47. An entry with two numbers is a merge.
