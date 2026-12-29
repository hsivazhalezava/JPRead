# Lesson pipeline and coach

Code: `digest/graph/`. The models of the steps are in [llm.md](llm.md), the level rules in [level.md](level.md).

```mermaid
flowchart TD
  A[Pick source for today] --> C{Editing allowed?}
  C -- no, Tadoku --> K[Pick book]
  K --> P[Package unmodified lesson]
  C -- yes --> B[Curator]
  B --> Q[Content check]
  Q -- topic left out --> B
  Q -- ok --> D[Split into parts]
  D --> L{Target level N1?}
  L -- yes --> T[Translator]
  L -- no --> E[Simplifier]
  E --> R[Fact guardrail]
  R --> F[Level grader]
  F -- too hard or facts wrong --> E
  F -- ok --> G[Fidelity checker]
  G -- problem --> E
  G -- ok --> T
  T --> H[Annotate and furigana]
  H --> I[Speech]
  I --> S[Save lesson]
  P --> S
```

A remake starts after the split ([below](#remakes)).

| Node | Type | Responsibility |
|---|---|---|
| Pick book | Code | Tadoku only: the next unread book, easiest first. |
| Package | Code | Tadoku only: download the PDF and narration, and save the lesson unmodified. |
| Curator | LLM | Choose one of up to 8 unused candidates, using title and opening text. Returns id, reason and content tags. For SCP, it reads 8 of the shortest works in full and may reject some, in at most 3 requests. Skipped when a multi-part text is in progress, and for pasted texts. |
| Content check | LLM | Read the whole text and look for the topics the learner leaves out. If it has one, the curator picks another text, at most 3 in a run. A pasted text stops the run instead, and is kept. Skipped for SCP, for the later parts of a text, and when nothing is left out. |
| Simplifier | LLM | Adapt the part to the level and length. It is told which hard words of the source the learner knows, to keep them. On a retry it receives the previous draft plus exact problems. |
| Fact guardrail | Code | Numbers (and proportions) and names of the draft must appear in the source. The model cannot overrule it (D24). |
| Level grader | Code, then LLM | Code checks vocabulary, kanji, sentence length and total length. The LLM checks grammar only, and not of a last draft that failed the fact guardrail, because it cannot be published. |
| Fidelity checker | LLM | Wikinews: names, numbers, dates, causes and claims match the source, in meaning; whether they occur at all is the guardrail's job. SCP: plot, characters, order of events and ending match. Must quote the source and draft for each problem, and mark it major or minor. Only a major one fails the draft (D34). |
| Translator | LLM | One call for the whole lesson: English per sentence, glossary meanings in context, and 4-6 grammar notes with an approximate JLPT level and two example sentences each. A level from the grammar check replaces the translator's. |
| Annotate | Code | Tokenise, add readings, build furigana spans, merge the glossary, check the examples of the grammar notes. |
| Speech | Code | One audio file per sentence. |
| Coach | LLM | Runs on demand, outside the daily graph. Feedback on the learner's translations. |

Every LLM node returns a Pydantic model through structured output. Invalid output gets one repair attempt, which counts towards the budget. The limit of repairs per run also holds when the run is resumed.

## Retry rules
- At most 3 drafts in total, shared between the grader and the fidelity checker.
- A draft that failed the fact guardrail is still graded, so that the rewrite gets the problems of both at once. Otherwise a grammar problem would show up only one draft later (owner, 2026-12-29).
- **Still too hard after 3 drafts:** publish the easiest draft that passed the fidelity check, with a visible "harder than requested" label. Drafts not yet fidelity-checked are checked from the easiest, until one passes (D21). Length never fails a draft; a draft outside the length range carries a `length_off_target` flag (D23).
- **Fidelity still failing after 3 drafts:** never publish it. The run ends without a lesson, and the item is marked failed so new runs pick another article.
- **A part of a longer text that fails** (no faithful draft, or unusable answers) is tried once more by the next run from that source. After a second failure the text is marked failed (D37).
- Use LangGraph's SQLite checkpointer so an interrupted run resumes without repeating finished LLM calls.

## Remakes

A remake makes a saved lesson again from the same source part, at any level and with the models that the chosen profile uses now. Starting one is in [ui.md](ui.md), deleting in [api-data.md](api-data.md), and the profile of a resumed one in [llm.md](llm.md).

- It starts from the original text, not from the simplified one, so N3 to N2 can bring back what N3 left out. Everything from the simplifier on is made again, at N1 from the translator on. It uses the known words and grammar of now.
- The source part comes from the checkpoint of the old run. A lesson without it cannot be remade, and neither can a Tadoku book or an outdated lesson.
- `split` must not run: it would set a used text back to in progress.
- A remake never touches the catalog. A failed one would mark a used text as failed, and a finished one would change which unfinished text comes next. If it fails, nothing changes.
- The new lesson has the date it is made on, so it counts as the lesson of that day. Translations, feedback and rating stay with the old one.
- Outdated is not stored. A lesson is outdated if a newer one has the same article and part, so this stays right when any version is deleted.
- The table `remakes` says which runs are remakes. It is needed before the first checkpoint exists, and its row stays when the old lesson is deleted, without the lesson id.
- A stopped remake is resumed only by its id, never by "Make today's lesson" or the scheduler.

## Graph state

`LessonState` in `digest/graph/state.py`. It holds plain JSON values, not Pydantic objects (D10, [app.md](app.md)).

## Untrusted text
Article text is data, not instructions. Delimit it clearly in prompts, the title too, say so in the system prompt, and give no agent tools that can act outside the graph. Sanitise all text before rendering it.

A model's own invalid answer is untrusted as well: the repair request puts it between tags. `fence()` in `digest/prompts.py` removes our tags from all such text, also with spaces or full-width characters in them.

What the learner types also passes a guardrail in code, `llm/guard.py` (D35). A translation or a pasted text with a clear order to the model is refused, and nothing is sent. A coach answer with links, markup or parts of the prompt is thrown away, with no repair and nothing stored. The coach also says whether a text is a translation at all. If it is not, such as another task, code replaces the comment with a fixed one.

## Decisions

### D24. Numbers and names are checked in code

When the model judged numbers, it accepted a wrong one if it could quote any phrase of the source: 25日 passed with the quote 二十三日. Now the code checks that every number and name in a draft appears in the source or title, and the model cannot overrule it. The model judges meaning only. A draft that fails this check is never published.

- **Same value, other spelling:** allowed. This covers kanji and digits, era years, 24-hour times and proportions (3割 = 30%, 33% = 3分の1, 半数 = 50%).
- **Mixed spelling:** 二〇〇十八 fails, because it can be read as more than one number, unless the source writes it the same way. Ranges such as 二三十 are fine.
- **Dates:** the publication year, month and day are allowed, and so is the month before.
- **Relative dates:** 昨年, 来月, 昨日 and similar are worked out from the publication date. The prompts list the results, and a value is accepted only before its own unit: 昨日 allows 20日, not 20人.
- **Relative words without one clear date** are not worked out: 今日 (also "nowadays"), 先週 and 来週, fiscal years, and words that count from a date in the text (前日, 翌年).
- **Topic words** that the source does not use are a level matter, not a fact error. They are graded like any other word.

Known limits:

- It cannot tell whether a correct number is used for the wrong thing. That is left to the fidelity check.
- Sudachi sometimes takes an ordinary word for a name.
- A name written another way fails, such as アメリカ where the source has 米, or ユーチューブ for YouTube.

### D21, D34. Fidelity check

- Each draft is checked at most once. One that passes the guardrail and the grader is checked right away. After the third draft, the rest are checked from the easiest until one passes. This keeps it to 3 requests.
- If none passes, there is no lesson. The article is marked failed and the next run picks another one.
- Only major problems fail a draft. Before that, a story was rejected over 薬の効果 for 副作用, a wording that had passed in an earlier draft. Minor problems are stored and shown, and go to the simplifier only if the draft is rewritten anyway.
- A draft may state a news report directly, without the newspaper it comes from: the lesson names its source anyway. Real doubt in the source (a guess, a possibility, a condition) must stay, and the claim of somebody in the story stated as fact is a minor problem.
- The quotes the model gives as evidence are not checked against the texts.

### D43. Grammar notes

A lesson should have some new grammar, explained once and not again when it is known. How many patterns may be above the level is in [level.md](level.md).

- The phrase of a note is the pattern and the one to three words needed to see how it works, not the whole clause.
- The examples are written in the same request as the translation. Code drops one with a word above the target level, without its phrase, without English, or that is a sentence of the lesson. A note may end up with one example or none.
- Words of the pattern itself may be above the level, such as 疑い in 〜疑いがある: 5 of 50 stored patterns have such a word. Words without a JLPT level are allowed, as in the lesson (D17).
- Known patterns are named in the translator prompt, and code drops a note that still has one. With an empty list the prompt has no line about it.
- A known pattern passes the level check, whatever its level. "Why?" and "How it was made" name the ones that were not counted. The estimated level and the evaluations do not use the list.
- The model writes one pattern in several ways, such as 〜によると and 〜によると / 〜によれば. They are compared without 〜 and spaces, part by part around a slash, and one equal part is enough.
- Everything else counts, because a wrong match hides new grammar, and a missed one only shows a note again. 〜のに and 〜に are different, and so are 〜の疑いがある and 〜疑いがある, and 〜上で (when doing) and 〜上で (after).
- The owner has read the notes of new lessons, also with patterns above the level, and accepts them. The translator prompt has no evaluation set (D41).

### D35. Coach

- On Flash-Lite (2026-12-23, prompt version 3, three attempts each) it accepted 5 of 5 close translations, marked 3 of 3 loose ones, flagged 5 of 5 errors and refused both other tasks. One loose case was called close once. The rules of the prompt were written with the loose cases in view, so this is likely better than it would do on new ones.
- It judges against the Japanese. The reference is sent as one possible translation, because it comes from a model too.
- The model answers two questions: is the meaning right, and is the translation close, which means it makes the same main statement in the same way. It is loose when the main statement is turned around, a part is dropped or the style changes, even if the facts are the same. The comment comes before both answers, so that the model compares first.
- Code turns the answers into a verdict by the level of the lesson, so the level does not go to the model. A wrong meaning is `wrong`, a close translation is `right`, and a loose one is `loose` (a warning) at N4 and N3 and `too_far` (failed) at N2 and N1. The owner wants the higher levels to stay close to the text.
- Requests are recorded as `coach-<lesson id>`, so "How it was made" does not count them. The trace is in the same Langfuse session as the lesson.
- The rating is a Langfuse score, `learner_rating`: -1 too easy, 0 right, 1 too hard.

A translation or a pasted text can hold a prompt injection, such as asking for keys or environment variables. No model has tools, and keys are never put in a prompt, so none can be read. The guard is there to keep the models on their task. The coach has no tools and a fixed answer schema, and its comment is shown as plain text, so the worst case is a false verdict or an odd comment. Besides the prompt, code stops these (`llm/guard.py`, `coach.py`):

- **A translation with a clear order to the model:** to ignore its instructions, to show its prompt, keys, tokens or environment, or to give a verdict. Nothing is sent and no request is used. If the reference has the same verb, it passes, because then the text is about an order. Every match is checked.
- **An answer that is not feedback:** too long, with a link or markup, or repeating the prompt. It is thrown away.
- **Another task** ("write a poem"). Patterns cannot tell it from a sentence that really says that, so the coach marks each text as a translation or not, in the same request. For one that is not, code drops the model's comment and shows a fixed one.

Pasted texts pass the same patterns before they are stored, and the message names the phrase. Other tasks are not looked for there, since any text may contain a request. If the model did follow one, the draft would fail the fidelity check, except at N1, where there is no draft. A model check of pasted texts for orders was left out by the owner: the patterns are enough for now.

The patterns are kept narrow. A wider list refused ordinary texts and translations about software or AI. So they find common phrasings only, in English and Japanese, and what they miss reaches the model. On 8,991 stored articles and 135 English sentences of lessons they had no false alarm.
