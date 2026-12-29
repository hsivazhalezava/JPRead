# API and stored data

Code: `digest/api/`, and `db.py`, `db_articles.py` and `db_lessons.py` in `digest/`. The models are in `digest/models.py`, and the requests and responses in `digest/api/schemas.py`.

## Stored data

Tables: `articles`, `lessons`, `runs`, `tadoku_books`, `catalog_items` (with used/failed status), `coach_feedback` (learner translations and the coach's comments), `saved_words`, `known_words` (words the learner knows), `known_grammar` (patterns the learner knows), `lesson_ratings`, `lesson_progress` (last step, started, finished), `part_failures` (failed parts of longer texts), `llm_calls`, `llm_costs`, `run_models` (the model of each step of a run), `remakes` (which runs are remakes, and the lesson each was started from), `settings`.

A saved word keeps its dictionary form, reading and English meaning. The meaning is the one from the lesson glossary, or from JMdict if the word is not in it. Saving the same word twice keeps one entry. There is no spaced review in the app.

A known word keeps the same fields. The two lists are independent, and a word can be in both. Known words have no CSV export, because they are not for study (D44).

Saved words, known words and known grammar do not belong to a lesson. `lesson_id` only says where one was first met, and is cleared if that lesson is deleted.

Only words of the lesson can be saved or marked as known. The spelling and reading must both match a word of the lesson, and the meaning comes from the lesson or JMdict, not from the request. The exception is Undo: a removed entry is put back as the list had it, so that it does not need its lesson.

A word that is all katakana has its reading in katakana, any other word in hiragana, also 消しゴム and サボる.

**Deleting.** A lesson is one adaptation of a part of a text. Deleting it deletes that adaptation completely (`digest/delete.py`): the lesson with its progress, rating, translations and feedback, its run, checkpoint and files, and the unfinished remakes started from it.

- If the part has another version (a remake, or the lesson it was started from), nothing else is deleted. The other version has its own copy of the source text, and the text stays used.
- If it is the only version of its part, the whole text is deleted: the lessons of all its parts, in all versions, and its stopped runs.

- LLM requests and their cost stay, because the limits count them. So does the Langfuse trace, which is on another server.
- Audio files are named by their content, so lessons with the same sentence share them. One that another lesson uses stays.
- A run stores its article only when its lesson is ready, so the text of a stopped run comes from its checkpoint.
- The database rows go first, in one transaction, then the checkpoints and the files. If the app stops in between, only unused files are left, not a broken lesson.
- A text that is deleted as a whole can be offered again, from its first part, and is checked again for the topics left out (D38). Otherwise a pasted text is erased, and the entry of any other text stays, marked as used, because the next import would offer the text again.
- It takes the lock of a run. Code that changes a saved lesson without that lock uses `update_lesson`, not `save_lesson`, which would bring back a lesson deleted in the meantime.

**Sync.** `digest sync` brings saved lessons up to date after a change to the tokens, the furigana or the word list (`digest/sync.py`). There is no button and no automatic start, because that is rare.

- It works out all words of the sentences and grammar examples again, not only missing fields. A glossary entry takes the reading and level of its word in the text. Which words are in the glossary, and their meanings, stay.
- Everything that came from a model stays. So does the estimated level, because it records how the lesson was graded.
- So the app needs no special handling for older lessons. The exception is the defaults in `LessonToken`: a stopped run can have words without the newer fields in its checkpoint. Sync again after resuming one from before such a change.
- Back up `data/digest.sqlite` first, because sync writes over the stored lessons.

The CSV export is UTF-8 with the columns `word`, `reading`, `meaning`, named in Anki's `#` header lines, because Anki would import a normal header row as a card. It is for personal study. It holds single words and no article text, so it covers words from any lesson. Meanings from JMdict are CC BY-SA 4.0.

## API

| Method | Path | Purpose |
|---|---|---|
| GET | `/api/status` | Missing data (word list, dump, JMdict), LLM key, profile, tracing |
| GET | `/api/lessons/today` | Today's lesson, and the latest run for today. A remake that stopped is left out, and is only in `/api/runs/unfinished` |
| GET | `/api/lessons` and `/api/lessons/{id}` | History and detail. `is_remake` marks a remake, and `newer_id` is the lesson that replaced an outdated one |
| GET | `/api/lessons/{id}/remake` | What a remake can use: levels, and the models of both profiles with the reason if one cannot be used. Also the models the lesson was made with. 409 if it cannot be remade |
| DELETE | `/api/lessons/{id}` | Delete a lesson, and its whole text if its part has no other version. `offer_again=true` then keeps the text for new lessons. 409 while a lesson is being made |
| POST | `/api/lessons/{id}/audio` | Generate missing audio |
| GET | `/api/audio/{file}` | A sentence's audio |
| GET | `/api/lessons/{id}/book.pdf` and `book.mp3` | The files of a Tadoku lesson, unchanged |
| GET | `/api/meanings` | JMdict meaning of a word that is not in the lesson's glossary |
| POST | `/api/runs` | Start or resume generation. A new run can name its source. With `remake_lesson_id` it makes that lesson again, with an optional `level` and `profile` |
| GET | `/api/runs/unfinished` | Paused and interrupted runs of any day, and runs that failed in the last 2 days |
| GET | `/api/runs/{id}` | Run status |
| GET | `/api/runs/{id}/events` | Progress as server-sent events: steps starting and ending, messages, status |
| GET | `/api/runs/{id}/making` | "How it was made": article choice, drafts with every check's reasons, LLM calls. The draft of a call is not stored: `call_drafts` works it out from the order, and gives none if that does not add up |
| POST | `/api/lessons/{id}/coach_feedback` | Coach feedback on one or more translations, in one LLM call. Stored with the translations, and part of the lesson from then on |
| PUT | `/api/lessons/{id}/progress` | Last step opened, and whether the lesson is finished |
| POST | `/api/lessons/{id}/rating` | Optional: too easy, right or too hard |
| GET, POST | `/api/words` | List and add saved words |
| DELETE | `/api/words/{id}` | Remove a saved word |
| GET | `/api/words/export.csv` | Download the word list as CSV |
| GET, POST | `/api/known_words` | List and add known words |
| DELETE | `/api/known_words/{id}` | Remove a known word |
| GET, POST | `/api/known_grammar` | List and add known grammar patterns. Only patterns of a lesson's notes |
| GET | `/api/lessons/{id}/known_grammar` | The notes of a lesson that are known, also in another spelling |
| DELETE | `/api/known_grammar/{id}` | Remove a known pattern |
| POST | `/api/undo` | Put back a removed saved word, known word or known pattern, with its old id and date |
| GET | `/api/paste` | The pasted text the next lesson would use, if one is waiting or has parts left |
| POST | `/api/paste` | Store a private article. A run with the source `paste` makes its lesson |
| GET, PUT | `/api/settings` | Level, voice, exclusions, monthly spending limit |

Bind services to `127.0.0.1` only.
