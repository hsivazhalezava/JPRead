# Langfuse sync

Goal: see the prompts and evaluation cases in Langfuse. The files in Git stay the source of truth.
Areas: [app](../areas/app.md) (Langfuse), [evaluation](../areas/evaluation.md).

## Steps

- [ ] A command that sends the prompts in `prompts/` to Langfuse, with their `version:`
- [ ] A command that sends the cases in `evals/cases/` to a Langfuse dataset

## Acceptance criteria

- [ ] Running a command twice without changes creates nothing new
- [ ] Nothing is read back: the app and `digest eval` still use the files
- [ ] Without Langfuse keys the commands say so, and everything else works

Check the current Langfuse docs before starting.
