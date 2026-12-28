# Delete lessons

Goal: delete a text and everything made from it in the app, instead of by hand in the database.
Areas: [api-data](../areas/api-data.md), [ui](../areas/ui.md), [sources](../areas/sources.md), [app](../areas/app.md) (D26).

## Behaviour

**Asking first**
- Each lesson in the Library has "Delete", Tadoku books too. It only opens a panel. The panel names the lesson, lists what goes, with the lessons of the other parts, and says that it cannot be undone.
- The lesson is deleted by a second button in the panel. The focus starts on "Cancel", so pressing Enter twice deletes nothing.

**What is deleted**
- Deleting a lesson deletes its whole text: the lessons of all its parts, and its stopped, paused and failed runs. Parts without a lesson are not made any more.
- Of each lesson: progress, rating, translations and coach feedback, also the translations typed in this browser.
- Of each run: the checkpoints and "How it was made".
- The audio files, except those that a lesson of another text uses: files are named by their content, so lessons with the same sentence share them. For a Tadoku book, its PDF and narration.

**What stays**
- Saved words, known words and known grammar. They do not belong to a lesson: the lesson is only a note of where they were first seen, and that note is cleared.
- LLM requests and their cost, because the daily and monthly limits count them.
- The Langfuse trace, which is on another server.

**The text**
- The panel has the option "Offer this text again", off at first.
- Off: the text does not come up again. A pasted text is erased, because it is private and exists only here. The entry of a Wikinews, SCP or Tadoku text stays, marked as used, because without it the next import or book list would offer the text again.
- On: the text goes back to the unused ones, from its first part, and is checked again for the topics left out. Its earlier failures are forgotten. A pasted text waits for a new lesson.
- A Tadoku book that is offered again is usually the next one, because the easiest unread book comes first.

**When**
- Not while a lesson is being made: the button says why. Deleting takes the same lock as a run, so it cannot remove files or checkpoints that the run needs.
- If today's lesson is deleted, Today offers a new one.

## How

- Words and grammar do not need their lesson ([api-data](../areas/api-data.md)), so deleting it only clears their `lesson_id`.
- A run stores its article only when its lesson is ready, so the text of a stopped run comes from its checkpoint.
- Making audio and `digest sync` can end after a lesson was deleted. They only update lessons, so they do not bring it back.
- The database rows go first, in one transaction, then the checkpoints and the files. If the app stops in between, only unused files are left, not a broken lesson.

## Steps

- [x] 1. Words and grammar do not need their lesson, also for Undo
- [x] 2. Delete a text with everything listed above, and the option to offer it again. Endpoint
- [ ] 3. Library: "Delete" and its panel
- [ ] 4. Once, by hand and with a backup: remove what lessons deleted in the database left behind. On 2026-12-26 these were 10 finished runs with checkpoints, and 58 of 116 audio files that no lesson uses

## Acceptance criteria

- [x] A test: after its lesson is deleted, a saved word, a known word and a known pattern are still there, without a lesson, and the CSV is the same. Each can be removed and put back with Undo
- [x] A test: no table has a row of the deleted lessons or their runs, except `llm_calls` and `llm_costs`, and the counts of requests and cost do not change
- [x] A test: the checkpoints and audio files are gone, and a file that another lesson uses is still there
- [x] A test: deleting one part of a longer text deletes the lessons of all parts, and the stopped runs of the text, but no run of another text
- [x] A test: with the option off, neither the text nor its remaining parts are offered again
- [x] A test: with the option on, a text starts again from its first part, and is checked again for the topics left out
- [x] A test: a pasted text is erased with the option off, and kept with it on
- [x] A test: audio that is finished after the lesson was deleted does not bring it back
- [x] A test: deleting is refused while a run holds the lock
- [ ] Tests: opening the panel and pressing Enter or Escape deletes nothing, and a lesson can be deleted by keyboard
