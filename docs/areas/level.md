# Level, length, word list and dictionary

## Level and length

Length is measured in Japanese characters, excluding whitespace, relative to the source part.

| Level | Target length | Adaptation |
|---|---|---|
| N4 | 50-60% | Short, easy sentences; keep every main fact |
| N3 (default) | 70-85% | Keep all main content; simplify grammar and rare words |
| N2 | 90-100% | Replace only what is above N2 |
| N1 | 100% | No adaptation; glossary and notes only |

- Texts of up to `full_length_chars` (default 600) are simplified but not shortened: 90-110% at every level below N1 (D18).
- Split long texts at paragraph boundaries into parts of about 1,200 source characters. A paragraph that would fill more than one part is cut at line breaks or between sentences. Never compress to avoid a split.
- `stretch_words` (default 12) is how many distinct words per lesson may come from the next level up. They are always in the glossary.
- `hard_words` (default 4) is how many distinct words may be two or more levels up, besides the topic words. They are always in the glossary too.
- `stretch_grammar` (default 2) is how many different grammar patterns per lesson may come from the next level up. None may come from higher levels.
- `max_unlisted_share` (default 12%) is how many of the distinct content words may have no JLPT level, besides the topic words (D17).
- The UI can show the source text beside the adapted text, at every level (D40).
- JLPT publishes no official vocabulary list. Show levels as "about N3", with the reasons, never as a certified level.

## Level grader

Code stage:
1. Tokenise with SudachiPy and normalise to dictionary form.
2. Ignore particles, punctuation, numbers, proper nouns, unknown katakana words and terms from the SCP glossary.
3. Look up each remaining word in the JLPT word list, and classify it as at or below target, one level above, two or more levels above, or unlisted.
4. Pass when all of these hold:
   - at least 82% of content words are at or below target, not counting unlisted words, compared as a whole percentage
   - distinct words from the next level up are within `stretch_words`
   - distinct words two or more levels above are within `hard_words`, not counting glossed topic words (maximum 3)
   - distinct words without a JLPT level are within `max_unlisted_share`, not counting topic words
   - length is not a pass condition (D23). A length outside the range above, with 5 points of tolerance, is reported and labelled `length_off_target`.
5. Report unlisted words separately and pass them to the LLM stage.

Words the learner knows count as easy in all of this, also unlisted ones, and their kanji give no warning. They are not in the glossary, and the examples of grammar notes may use them. The estimated level ignores the list, and evaluations never use it. The report names the known words that would have counted, and "Why?" and "How it was made" show them. Which words of a text a known word covers is in D44.

LLM stage, only if the code stage passes: identify grammar above the target level and judge the unlisted words. It must quote each offending phrase. Up to `stretch_grammar` different patterns from the next level pass. If there are more, all of them are sent back, with how many to rewrite. Any pattern from two or more levels up fails the draft. Known grammar does not count, and spellings of one pattern count once. The simplifier is still asked for no grammar above the target: the allowance only decides what the check lets through. The translator is told which patterns above the target the chosen draft has, so that they get a note. Hard unlisted words are warnings and do not fail a draft (D17).

`GradeReport` contains pass/fail, estimated level, coverage, offending words, offending grammar, the grammar within the limit and length ratio. The thresholds are in `config.yaml` under `lesson` and in `digest/grading/rules.py`.

Word levels: the JLPT word list, supplied by the learner and not committed (D5). `data/jlpt/README.md` says where to save it and in which format. Without it the app starts and names the missing file, but cannot generate lessons. No level is changed by code.

The code stage also reports two warnings, which never fail a draft and are not sent back to the simplifier (D14): sentences over 50 (N4), 70 (N3) or 90 (N2) characters without punctuation, and kanji two or more levels above target.

Dictionary meanings: JMdict (English, `JMdict_e`), CC BY-SA 4.0 (D13). Download it with a script and do not commit it. Acknowledge EDRDG in Settings, and provide a way to update the data. Anything exported that contains JMdict text is CC BY-SA.

## Decisions

### D5. JLPT word list

There is no official list, so levels are estimates. The learner supplies the list: their own JLPT set, or [Robin Pourtaud's Kaggle dataset](https://www.kaggle.com/datasets/robinpourtaud/jlpt-words-by-level) (CC BY-NC 4.0, from Jonathan Waller's tanos.co.uk lists), brought into the format of `data/jlpt/README.md`. It is not in Git.

- A word without a row counts as unlisted, not as N1.
- Spelling and reading must both match. Matching either one gave 種 read しゅ the level of たね.
- A reading that differs only by rendaku (箱 read ばこ) or kana spelling (身近 read みじか) counts as the listed one, unless it has its own row. The list has other readings of a word, such as 言う read ゆう, as rows of their own.
- Another spelling with the same reading counts only if it has the same kanji (上る for 上がる) or the same normalized form in Sudachi (できる for 出来る). One shared kanji is not enough: 本島 was taken for 本当, and 内戦 for 内線.
- Sudachi takes 感じた for the old verb 感ずる. It counts as 感じる, but a text that has 感ずる or 感ぜず keeps the old verb and its level.
- A word in kana that the list has only in kanji gets the easiest level with that reading, unless Sudachi knows which word it is. This is a guess: おく is usually 置く, but can be 奥.
- Affixes such as ～回 match by spelling only, because their reading changes: 三本 is さんぼん.
- The limits in "Level grader" and "Level and length" above are judgement calls.

### D17, D19, D20. Limits on hard and unlisted words

- Many ordinary words (サッカー, 容疑者) have no JLPT level, so a single one must not fail a draft. A share of the distinct content words may be unlisted (`max_unlisted_share`). The model's opinion of them is only a warning.
- Words are counted once each, not per occurrence. In an article about an arrest, 容疑者 alone was almost half of the unlisted share.
- Not counted: hiragana in brackets after kanji, as in 真摯（しんし） and 彼（ら）, proper nouns, katakana words Sudachi does not know (mostly foreign names), SCP terms, and topic words with their parts.
- The feedback says how many words to replace, and to keep names. Given only a list, the model replaced nearly everything: 厚生労働省 became 国の役所.

Rejected:

- Recognising ministries and laws by their capitalised English name in JMdict. It also caught ordinary words such as 立ち入り禁止 ("Keep Out"). Ministries therefore still count as unlisted.
- Counting frequent unlisted words as N3. Many of them are hard, such as 喚問 and 派閥.

### D44. Known words

The list is a filter for the app, not a list to study. It is independent of the saved words.

- Words are matched by dictionary form and reading together, whichever kana the reading is in. The reading is Sudachi's and can be wrong: 種 in 種をまく is read しゅ ([word readings](../features/word-readings.md)).
- A known word also covers another spelling with the same reading and normalized form, if that spelling has no new kanji. 子供 covers 子ども, but not the other way round, and 測る does not cover 計る, although Sudachi normalizes both to 測る.
- 使う does not cover 使える: a form with a reading of its own is another word.
- A compound is known only if it was marked itself. Its meaning can differ from that of its parts: 手 and 紙 do not give 手紙.
- A known topic word does not use up one of the 3 places.
- The simplifier prompt names the known words of the source that would count as hard or unlisted, and says to keep them. Otherwise the model replaces them before the check sees them. Without such words the prompt has no line about it, so the evaluation baselines stay valid.
- The estimate ignores the list, so a text can be "about N2" and still pass at N3. "Why?" then says that it is harder for most learners. It does not say that the known words made it fit, because the estimate can also come from the grammar.
- The owner has checked with a pasted text that the model keeps known words. No evaluation set measures it.

### D14. Kanji and sentence length are warnings

Long sentences and hard kanji are reported, but do not fail a draft and are not sent to the simplifier. The sentence limits are guesses, and a kanji's level is only that of the easiest listed word written with it.

### D18, D23. Length

- Length never fails a draft. It used up most retries while the level was already fine. A lesson outside the range gets the `length_off_target` label.
- The range is still given to the simplifier as a guide. A draft that goes back for another reason gets a length note with it.
- Texts of up to 600 characters are not shortened. Asked to cut a 413-character article, the model dropped its last paragraph.
- A lost main fact is caught by the fidelity check, not by length.

### D37. Texts with several parts

- Five of six unused SCP works have more than one part. Short ones come first, so this shows late.
- A failed part used to end the whole text. The owner chose to try it once more. A second failure ends the text, so that it cannot block its source. A text with one part is still given up at once.
- 58 stored texts had a part of over 2,400 characters, up to 30,000, because they have no blank lines. Such a paragraph is now cut at line breaks or between sentences.

### D13. JMdict and the glossary

- [EDRDG's licence](https://www.edrdg.org/edrdg/licence.html) is CC BY-SA 4.0. It asks for credit on a sources screen and a way to update the data (`digest wordlist fetch --refresh`). Only the English meanings are used, since other languages have separate copyright holders.
- A lesson or export that contains JMdict meanings is CC BY-SA 4.0, also when its text is CC BY.
- JMdict is parsed once into an SQLite index, because reading the whole file took over a second, twice per run. Loading the word list builds it, so a bad download fails before any LLM request.
- Meanings come from the translator, which knows the context. JMdict fills the gaps. A compound it does not have is explained by its parts (容疑 + 者), but only if every part has a meaning. Otherwise the word is listed without one.
- Grammar notes that do not match the text are dropped, not repaired.

### D46. Word forms

A verb or adjective is shown as one word with its endings, and its card names the forms: 作られました is passive, polite, past. Fixed rules in `digest/grading/forms.py`, no model. The harder forms are in [more word forms](../features/word-forms-more.md).

- A form is not a new word. Level, glossary, known words, Save word and the grader use the separate tokens and the dictionary form, so no lesson is graded differently. The first token of a word has its forms and the number of tokens that follow.
- A word with an ending that has no name yet stays split. The app never shows only some of the forms of a word. `digest forms` shows such an ending as "?".
- 故障して is 故障 and して, so that 故障 keeps its own level and meaning. Nothing joins after て: 読んでいる is 読んで and いる.
- だ and です after a noun or na-adjective are words of their own. だった, じゃない and ではない are forms of だ. である is a dictionary form of its own, as in JMdict.
- A na-adjective joins only な and に, also where Sudachi has a noun: 必要な. In 必要に応じて the に is a particle and does not join.
- 読める is a word of its own, with the form "potential". Sudachi has 読む as its normalized form, but that can also be another spelling (見つける, 見付ける), so the readings are compared. いける in kana is left out, because it is nearly always いけない, "must not".
- れる after a godan verb or する is "passive". られる is "passive or potential", because code cannot know which, but only "passive" after a causative.
- Phrases such as について get no form, or ついて would be the te-form of つく. Before いる, ある and おる the verb is literal and gets one: 体についている.

Known mistakes:

- Sudachi reads commands such as 黙れ as 黙れる without an ending. They get no name, and neither does a real 読め、 in the middle of a sentence.
- 行かされる is called the passive of 行かす, a verb that hardly exists.
- ではない is recognised by its words, so a literal "not at" (ここではない) is also taken for the negative of だ.
- The 少なく of 少なくとも (at least) is called "adverbial".
- A literal verb in kana that looks like a skipped phrase gets no form: 興味をもって.
