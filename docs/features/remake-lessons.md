# Remake lessons

Goal: make a saved lesson again from the same text, at another level or with the models used now.
A remake is a new adaptation of the article. If it fails or is deleted, only its own run, lesson and files are affected, never the article or the other adaptations.

Areas: [pipeline](../areas/pipeline.md), [llm](../areas/llm.md) (D41), [api-data](../areas/api-data.md), [ui](../areas/ui.md), [app](../areas/app.md) (D26).

## Behaviour

**Starting**
- A lesson has "Remake lesson", in its header. It opens a panel with the level, set to the lesson's own target. Any level from N4 to N1 can be chosen, also the same one. The level in Settings does not change.
- The profile, `lite` or `main`, can be chosen too, set to the active one. A profile that is not set up, or has no key, is refused before any request. The profile in the configuration does not change.
- The models are the ones a normal run with that profile would use at that moment. The panel shows them next to those the lesson was made with, and follows the choice of profile. The coach goes on using the active profile.
- The panel says that the new lesson starts from the beginning, and that it uses requests, or money with `main`.
- Not for Tadoku books, which are shown unchanged, and not for outdated lessons.

**What is made again**
- Everything from the simplifier on: drafts, checks, translation, glossary, grammar notes and audio. At N1 it starts with the translator.
- It always starts from the original text, not from the simplified one, so N3 to N2 can bring back what N3 left out.
- The curator and the content check are skipped, because the text is chosen already.
- It uses the known words and known grammar of now, so this is also how an existing lesson gets them.

**The result**
- The new lesson stands beside the old one, and the old one is outdated. Nothing is deleted: the learner deletes the one they do not want.
- Outdated lessons are in a collapsed table of their own at the end of the Library. They open and work as before, with a label and a link to the newer lesson.
- The new lesson has the same title, and the date of the day it is made. So it counts as today's lesson, for Today and for the scheduler, like any other lesson made that day.
- It has a "Remake" badge, also after the old lesson is deleted.
- The new lesson is New. Translations, feedback and rating belong to the old sentences and stay with the old lesson.
- If the run fails, nothing changes. A failed remake does not count as a failure of the text, and a finished one does not change which part comes next.

**Deleting** ([api-data](../areas/api-data.md) has the rules of now)
- If the same part has another version, only the chosen version is deleted, with its translations, feedback, rating, run and files. The text stays used.
- If the newer lesson is deleted, the old one is no longer outdated. If the old one is deleted, the newer one is not affected: it has its own copy of the source text.
- Deleting a lesson also deletes the unfinished remakes that were started from it.
- Deleting the only version of a part deletes the whole text, as now, with all versions of its other parts and its unfinished remakes. The learner chooses whether the text stays used or is offered again.
- The dialog says which of the two will happen. There is no button to delete all versions.

**Stopped remakes**
- Paused, interrupted and failed remakes are listed in the Library with the other stopped lessons, marked as remakes. One resumed on a later day becomes the lesson of that day (D26), and continues with the profile it was started with, whatever is active.
- Today shows a remake only while it runs, and then opens the new lesson. Neither "Make today's lesson" nor the scheduler resumes one.

## How

- The source part is taken from the checkpoint of the old run: article, `source_text`, `marked_text`, part numbers and catalog item. Checkpoints are deleted only with their lesson. Checked on 2026-12-29: all 9 saved Wikinews and SCP lessons have them. All of these texts have one part.
- The run starts with these values in its state, and the graph goes straight to where it goes after `split`. `split` must not run: it would set a used text back to in progress.
- Outdated is not stored. A lesson is outdated if a newer one has the same article and part. This stays right when any of them is deleted, also after several remakes.
- A new table, `remakes` (run id, lesson id), says which runs are remakes. It is needed before the first checkpoint exists. Its row stays when the old lesson is deleted, without the lesson id.
- `finalize` and `reject` leave the catalog alone in a remake. Otherwise a failed one would mark a used text as failed, and a finished one would change which unfinished text comes next.
- `part_finished` would refuse to resume a remake and hide it from the stopped lessons, because its part is finished from the start. Remakes skip that check.

## Steps

- [x] 1. Table `remakes`, and a run that starts from a saved lesson, without effect on the catalog. `digest run --remake <lesson id> --level N2 --profile main`
- [x] 2. Deleting one version, also in the dialog that is there now
- [x] 3. Pausing and resuming a remake, also with the other profile, without effect on "Make today's lesson" or the scheduler
- [x] 4. API: `POST /api/runs` takes the lesson, the level and the profile. Runs and lessons say whether they are a remake, a run which lesson it was started from, and a lesson which newer one it has. `GET /api/lessons/{id}/remake` has the models of the lesson and of both profiles, and whether each can be used
- [ ] 5. "Remake lesson" in the lesson, the badge, the outdated label and table, progress on Today, stopped remakes in the Library

## Acceptance criteria

- [x] A test: a remake at another level uses the same source part, with no request for the curator or the content check
- [x] A test: a remake uses the models of a normal run, also the fallback of `lite`
- [x] A test: with `lite` active, a remake can use `main`, with the models and the key of `main`. A profile that is not set up is refused before a run is created
- [x] A test: the new lesson has the date it was made on, and the old one is outdated
- [x] A test: when the new one is deleted, the old one is not outdated any more, and the text stays used
- [x] A test: when the old one is deleted, the new one is unchanged and still a remake
- [x] A test: deleting a lesson deletes its unfinished remakes
- [x] A test: after the last version is deleted, the text is used or offered again, as chosen
- [x] A test: of three versions, deleting the middle one leaves the first outdated
- [x] A test: after a failed remake, the old lesson and the catalog are unchanged
- [x] A test: remaking part 1 of a longer text does not change which part comes next
- [x] A test: a paused remake can be resumed, also before its first checkpoint, and also while the other profile is active
- [x] A test: "Make today's lesson" and the scheduler leave a paused remake alone
- [x] A test: a Tadoku lesson and an outdated lesson cannot be remade
- [ ] Tests: "Remake lesson" works by keyboard, and shows the old and the new models
- [x] Made by the owner: a real N3 lesson remade at N2 (2026-12-29)
