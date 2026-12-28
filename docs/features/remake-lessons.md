# Remake lessons

Goal: make a saved lesson again from the same text, at another level or with the models used now.
Areas: [pipeline](../areas/pipeline.md), [llm](../areas/llm.md) (D41), [api-data](../areas/api-data.md), [ui](../areas/ui.md), [app](../areas/app.md) (D26).

## Behaviour

**Starting**
- A lesson has "Remake lesson", in its header. It opens a panel with the level, set to the lesson's own target. Any level from N4 to N1 can be chosen, also the same one. The level in Settings does not change.
- The models are the ones a normal run would use at that moment. The panel shows them next to those the lesson was made with.
- The panel says that the new lesson starts from the beginning, and that it uses requests, or money with `main`.
- Not for Tadoku books, which are shown unchanged, and not for outdated lessons.

**What is made again**
- Everything from the simplifier on: drafts, checks, translation, glossary, grammar notes and audio. At N1 it starts with the translator.
- It always starts from the original text, not from the simplified one, so N3 to N2 can bring back what N3 left out.
- The curator and the content check are skipped, because the text is chosen already.
- It uses the known words and known grammar of now, so this is also how an existing lesson gets them.

**The result**
- The new lesson stands beside the old one, and the old one is outdated. Nothing is deleted: the learner deletes the one they do not want ([delete lessons](delete-lessons.md)).
- Deleting a lesson normally deletes its whole text. If the same part has another version, only the chosen version is deleted, with its own run and files, and the text stays used.
- Deleting a text also deletes its unfinished remakes.
- Outdated lessons are in a collapsed table of their own at the end of the Library. They open and work as before, with a label and a link to the newer lesson.
- If the newer lesson is deleted, the old one is no longer outdated.
- The new lesson keeps the date of the old one, so remaking an old lesson does not make it today's.
- The new lesson is New. Translations, feedback and rating belong to the old sentences and stay with the old lesson.
- If the run fails, nothing changes. A failed remake does not count as a failure of the text, and a finished one does not change which part comes next.

**Stopped remakes**
- Paused, interrupted and failed remakes are listed in the Library with the other stopped lessons, marked as remakes. Resuming one keeps the date of the lesson.
- Today shows a remake only while it runs, and then opens the new lesson. Neither "Make today's lesson" nor the scheduler resumes one.

## How

- The source part is taken from the checkpoint of the old run: article, `source_text`, `marked_text`, part numbers and catalog item. Checkpoints are deleted only with their lesson. Checked on 2026-12-26: all 14 finished Wikinews and SCP runs have them. All of these texts have one part.
- The run starts with these values in its state, and the graph goes straight to where it goes after `split`. `split` must not run: it would set a used text back to in progress.
- Outdated is not stored. A lesson is outdated if a newer one has the same article and part. This stays right when any of them is deleted, also after several remakes.
- A new table, `remakes` (run id, lesson id), says which runs are remakes. It is needed before the first checkpoint exists.
- `part_finished` would refuse to resume a remake and hide it from the stopped lessons, because its part is finished from the start. Remakes skip that check.

## Steps

- [ ] 1. Table `remakes`, and a run that starts from a saved lesson. `digest run --remake <lesson id> --level N2`
- [ ] 2. Failing, pausing and resuming a remake, without effect on the catalog, Today or the scheduler
- [ ] 3. API: `POST /api/runs` takes the lesson and the level. A run says which lesson it remakes, and a lesson which newer one it has
- [ ] 4. "Remake lesson" in the lesson, the outdated label and table, progress on Today, stopped remakes in the Library

## Acceptance criteria

- [ ] A test: a remake at another level uses the same source part, with no request for the curator or the content check
- [ ] A test: a remake uses the models of a normal run, also the fallback of `lite`
- [ ] A test: the new lesson has the old date and the old one is outdated. When the new one is deleted, the old one is not outdated any more
- [ ] A test: of three versions, deleting the middle one leaves the first outdated
- [ ] A test: after a failed remake, the old lesson and the catalog are unchanged
- [ ] A test: remaking part 1 of a longer text does not change which part comes next
- [ ] A test: a paused remake can be resumed, also before its first checkpoint
- [ ] A test: "Make today's lesson" and the scheduler leave a paused remake alone
- [ ] A test: a Tadoku lesson and an outdated lesson cannot be remade
- [ ] Tests: "Remake lesson" works by keyboard, and shows the old and the new models
- [ ] Made by the owner: a real N3 lesson remade at N2

## Open questions

- The date of a remake: the design shows the new date, and this file keeps the date of the old lesson.
