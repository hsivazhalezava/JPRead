# Roadmap

Open work only. How to work with this list is in [README.md](README.md). Items without a file need one before work starts.

## Next

1. **[Part of speech](features/part-of-speech.md):** the word card says noun, verb and so on, and particles get a shorter card.
2. **[Word readings](features/word-readings.md):** the reading that fits the sentence, for words such as 市場 that have several.
3. **[Delete lessons](features/delete-lessons.md):** completely, with an option to offer the text again.
4. **[Remake lessons](features/remake-lessons.md):** the same text again, at another level or with the models used now. The old lesson stays, marked as outdated.
5. **[Private texts use main](features/private-main.md):** pasted texts, and later private sources, never go to the free tier. Needed before any new private source.
6. **[Design update](features/design-update.md):** the screens follow v3 of the design, one at a time. Screens that another feature is changing wait for it.

Not planned in detail yet:

- **Rework "How it was made".** The page works, but the owner wants it changed. The details are still to be given.
- **Weekly rotation of sources.** A source for each day of the week. Needs the scheduler. To be decided again when there are more sources, because a week may have too few days for them. Settings has a placeholder for it (`PlannedSettings.tsx`).

## Improvements

- **[Evaluation sets](features/evaluation-sets.md):** separate articles for each set, harder cases, new sets, and current reports and baselines for all of them.
- **Check the grammar of every lesson.** Grammar is checked only in drafts that pass the word check, so a lesson published as harder than requested can have none checked. Check the chosen draft once before the translation, only for the notes and "Why?", without sending it back.
- **[Own grammar list](features/grammar-list.md):** optionally, the user can provide their own grammar list and skip the LLM grammar check. On hold until the owner's list is finished.
- **Hide the player in Read and Translate.** A way to collapse the player bar, for more room. The UI is still to be decided. The audio and the player's keys should go on while it is hidden.
- **[Langfuse sync](features/langfuse-sync.md):** prompts and evaluation cases.
- **Correct wrong furigana.** By hand, for names and what [word readings](features/word-readings.md) misses. `data/readings.yaml` corrects the audio only (D22).
- **Measure the `main` profile.** Quality, cost and thinking levels are not measured (D41). Needs billing.
- **Confirm the format of Gemini's 429 errors.** Waits until the first one is recorded. What to do then is in D8.

## Later

- **[Scheduler](features/scheduler.md):** today's lesson is made by itself once a day, from a random source. Until then, lessons are made by hand.
- Phone layout (D27)
- New sources
- Dictation exercise
- English lesson titles, as something the learner opens (D27)

## Last

- **[Release](features/release.md):** README, credits, samples and licence check. After the features, so that the recording shows the finished app.
