# Roadmap

Open work only. How to work with this list is in [README.md](README.md). Items without a file need one before work starts.

## Next

1. **[Remake lessons](features/remake-lessons.md):** the same text again, at another level or with the models used now. The old lesson stays, marked as outdated.
2. **[Word forms](features/word-forms.md):** a verb or adjective is one word with its endings, and the card names the form, such as te-form or passive.

## Improvements

- **Check the grammar of every lesson.** Grammar is checked only in drafts that pass the word check, so a lesson published as harder than requested can have none checked. Check the chosen draft once before the translation, only for the notes and "Why?", without sending it back.
- **[Own grammar list](features/grammar-list.md):** optionally, the user can provide their own grammar list and skip the LLM grammar check. On hold until the owner's list is finished.
- **Hide the player in Read and Translate.** A way to collapse the player bar, for more room. The UI is still to be decided. The audio and the player's keys should go on while it is hidden.
- **[Evaluation sets](features/evaluation-sets.md):** separate articles for each set, harder cases, new sets, and current reports and baselines for all of them.
- **[Langfuse sync](features/langfuse-sync.md):** prompts and evaluation cases. After the evaluation sets, because their cases will change.
- **Correct wrong furigana.** By hand, for names and what [word readings](features/word-readings.md) misses. `data/readings.yaml` corrects the audio only (D22). Known cases, all without a safe rule: 宇宙人 (うちゅうにん), also ブラジル人 and 台湾人; 超能力者 (ちょうのうりょくもの); 五分五分 (ごふんごぶん); 何曜日 (なんようひ); 三碧（ぞうへき） (さんぺき); 一列 (かずなみ); 二人三脚 (ふたりさんきゃく); 一期一会 (いっきいちえ); 四六時中 (よんじゅうろくじちゅう); 七転び八起き (はちおき).
- **More number readings by rule.** Wrong now: 四つ, 六つ and 八つ (よんつ, むいつ, ようつ), 何時に (いつに), 一日中 (いちにちちゅう), 二、三日 (に、みっか). In the audio only: 一部屋 (いちへや), 三分の一 (さんぷんのいち), 月1日 (つきついたち). The "!" does not show wrong numbers in the audio (D45).
- **[Private texts use main](features/private-main.md):** pasted texts, and later private sources, never go to the free tier. Until then, the owner makes `main` active before using a private text. Needed before any new private source.

## Later

- **[Word readings](features/word-readings.md):** the reading that fits the sentence, for words such as 市場 that have several. 何 and 1日 are done, and brackets are no longer part of the word before them. The readings an author gives in brackets can be done at any time, the rest waits for `onnxruntime` on Python 3.15.
- **[Scheduler](features/scheduler.md):** today's lesson is made by itself once a day, from a random source. Until then, lessons are made by hand.
- **Weekly rotation of sources.** A source for each day of the week. Needs the scheduler. To be decided again when there are more sources, because a week may have too few days for them. Settings has a placeholder for it (`PlannedSettings.tsx`).
- New sources
- Dictation exercise
- Pitch accent on the word card. [Kanjium](https://github.com/mifunetoshiro/kanjium) (CC BY-SA 4.0) has 87% of the words in the saved lessons, by spelling and reading
- Phone layout (D27)

## Last

- **[Release](features/release.md):** README, credits, samples and licence check. After the features, so that the recording shows the finished app.
