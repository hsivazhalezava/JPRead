# Roadmap

Open work only. How to work with this list is in [README.md](README.md). Items without a file need one before work starts.

## Next

1. **[Separate keys](features/separate-keys.md):** a free key for `lite`, a paid one for `main`.
2. **[Grammar notes](features/grammar-notes.md), step 1:** highlight in the text.
3. **[Known words](features/known-words.md):** words the learner knows do not count as hard. After the new word list is committed.
4. **[Grammar notes](features/grammar-notes.md), the rest:** more notes, examples, known grammar, and up to 2 patterns from the next level. Includes the grammar check evaluation set.

Not planned in detail yet:

- **Rework "How it was made".** The page works, but the owner wants it changed. The details are still to be given.

## Improvements

- **[Evaluation sets](features/evaluation-sets.md):** new sets, and current reports and baselines for all of them.
- **[Langfuse sync](features/langfuse-sync.md):** prompts and evaluation cases.
- **[Scheduler](features/scheduler.md):** what is missing before it can be turned on.
- **Weekly rotation of sources.** A source for each day of the week. Needs the scheduler. Settings has a placeholder for it (`PlannedSettings.tsx`).
- **[Word readings](features/word-readings.md):** the reading that fits the sentence, for words such as 市場 that have several.
- **Correct wrong furigana.** By hand, for names and what the item above misses. `data/readings.yaml` corrects the audio only (D22).
- **Measure the `main` profile.** Quality, cost and thinking levels are not measured (D41). Needs billing.
- **Confirm the format of Gemini's 429 errors.** Waits until the first one is recorded. What to do then is in D8.

## Later

- Phone layout (D27)
- New sources
- Dictation exercise
- English lesson titles, as something the learner opens (D27)

## Last

- **[Release](features/release.md):** README, credits, samples and licence check. After the features, so that the recording shows the finished app.
