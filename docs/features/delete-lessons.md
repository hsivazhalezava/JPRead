# Delete lessons

Goal: delete a lesson completely in the app, instead of by hand in the database.
Areas: [api-data](../areas/api-data.md), [ui](../areas/ui.md), [sources](../areas/sources.md), [app](../areas/app.md) (D26).

## Behaviour

**Asking first**
- Each lesson in the Library has "Delete", Tadoku books too. It only opens a panel. The panel names the lesson, lists what goes, and says that it cannot be undone.
- The lesson is deleted by a second button in the panel. The focus starts on "Cancel", so pressing Enter twice deletes nothing.

**What is deleted**
- The lesson with its progress, rating, translations and coach feedback, also the translations typed in this browser.
- Its run, the checkpoints and "How it was made".
- Its audio files, except those that another lesson uses: files are named by their content, so lessons with the same sentence share them. For a Tadoku book, its PDF and narration.
- Its unfinished remakes ([remake lessons](remake-lessons.md)).

**What stays**
- Saved words, known words and known grammar. They do not belong to a lesson: the lesson is only a note of where they were first seen, and that note is cleared.
- LLM requests and their cost, because the daily and monthly limits count them.
- The Langfuse trace, which is on another server.

**The text**
- The panel has the option "Offer this text again", off at first.
- Off: the text stays used and does not come up again. Later parts of a longer text go on as before.
- On: the text goes back to the unused ones, and is checked again for the topics left out. If the lesson was a later part, the text goes back to that part, and the next lesson from its source continues there. The panel says so. Earlier failures of the text are forgotten.
- A Tadoku book that is offered again is usually the next one, because the easiest unread book comes first.
- The option is missing while another lesson has the same part, such as a remade one.
- A pasted text is private and cannot come back from an import. So with the option off it is erased as well, unless it has other lessons or parts without a lesson.
- Wikinews and SCP texts and the entries of Tadoku books are never erased, because the entry is what says that they were used.

**When**
- Not while a lesson is being made: the button says why. Deleting takes the same lock as a run, so it cannot remove files or checkpoints that the run needs.
- If today's lesson is deleted, Today offers a new one. The [scheduler](scheduler.md) acts once a day, so it does not make another one that day if it has acted already.

## How

- Words and grammar do not need their lesson ([api-data](../areas/api-data.md)), so deleting it only clears their `lesson_id`.
- The database rows go first, in one transaction, then the checkpoints and the files. If the app stops in between, only unused files are left, not a broken lesson.

## Steps

- [x] 1. Words and grammar do not need their lesson, also for Undo
- [ ] 2. Delete a lesson with everything listed above, and the option for its text. Endpoint
- [ ] 3. Library: "Delete" and its panel
- [ ] 4. Once, by hand and with a backup: remove what lessons deleted in the database left behind. On 2026-12-26 these were 10 finished runs with checkpoints, and 58 of 116 audio files that no lesson uses

## Acceptance criteria

- [x] A test: after its lesson is deleted, a saved word, a known word and a known pattern are still there, without a lesson, and the CSV is the same. Each can be removed and put back with Undo
- [ ] A test: no table has a row of the deleted lesson or its run, except `llm_calls` and `llm_costs`, and the counts of requests and cost do not change
- [ ] A test: its checkpoints and audio files are gone, and a file that another lesson uses is still there
- [ ] A test: with the option off, the text is not offered again, and a longer text continues with its next part
- [ ] A test: with the option on, a text with one part is unused again, and a longer one continues with the deleted part
- [ ] A test: a pasted text is erased with its only lesson, but not while it has another lesson or a part without one
- [ ] A test: deleting is refused while a run holds the lock
- [ ] Tests: opening the panel and pressing Enter or Escape deletes nothing, and a lesson can be deleted by keyboard
