# Part of speech

Goal: the word card says what kind of word it is, such as noun or verb, and the card of a particle has only what a particle needs.
Areas: [level](../areas/level.md), [api-data](../areas/api-data.md), [ui](../areas/ui.md).

The design has it already: "Word card" in [HANDOFF.md](../design/HANDOFF.md).

## Behaviour

- The card shows the part of speech after the reading: ぎゃくてん · noun.
- It comes from Sudachi, which already gives one for every word. No request to a model.
- Labels in English, from Sudachi's first two levels:

| Sudachi | Label |
|---|---|
| 名詞 | noun |
| 名詞, 固有名詞 | proper noun |
| 名詞, 数詞 | number |
| 代名詞 | pronoun |
| 動詞 | verb |
| 形容詞 | i-adjective |
| 形状詞 | na-adjective |
| 副詞 | adverb |
| 連体詞 | prenominal |
| 接続詞 | conjunction |
| 感動詞 | interjection |
| 助詞 | particle |
| 助動詞 | auxiliary |
| 接頭辞, 接尾辞 | prefix, suffix |

- The label is Sudachi's and can differ from a textbook: 静か is a na-adjective, but 必要 is a noun, and 勉強 in 勉強する is a noun followed by a verb.
- The card of a particle or an auxiliary (ます, た) has only the word, reading, part of speech, meaning and grammar link: no level, no Save word.
- It is stored with each word of the lesson, so only new lessons have it. In older lessons the card stays as it is, and their particles and auxiliaries keep Save word.
- The glossary, the Words page and the CSV do not show it.

## Steps

- [ ] 1. Store the part of speech with each lesson word
- [ ] 2. Show it on the word card, and trim the card of particles and auxiliaries

## Acceptance criteria

- [ ] A test: every label in the table is given for a word of that kind
- [ ] A test: the card shows the part of speech, and nothing in its place for a word of an older lesson
- [ ] A test: the card of a particle and of an auxiliary has no Save word and no level, but keeps its grammar link
- [ ] In a new lesson, made by the owner, the cards show it
