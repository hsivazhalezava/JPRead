import { expect, it } from 'vitest';
import type { GrammarNote, Sentence } from '../../api/types';
import { clauseOf, grammarRuns, phraseRuns } from './grammarMarks';

const makeSentence = (...words: string[]): Sentence => ({
  index: 3,
  ja: words.join(''),
  tokens: words.map((surface) => ({
    surface,
    dictionary_form: surface,
    reading: surface,
    level: null,
    is_content_word: false,
    part_of_speech: null,
    forms: [],
    endings: 0,
    is_potential_verb: false,
    ruby: [{ text: surface, reading: null }],
  })),
  en: null,
  audio_url: null,
  check_reading: false,
});

const note = (phrase: string, sentence = 3): GrammarNote => ({
  sentence,
  phrase,
  pattern: `〜${phrase}`,
  explanation: '',
  level: null,
  examples: [],
});

/** Each run as its text and the phrases of its notes. */
const runs = (sentence: Sentence, notes: GrammarNote[]) => {
  return grammarRuns(sentence, notes).map((run) => [
    run.words.map(({ surface }) => surface).join(''),
    ...run.notes.map((n) => n.phrase),
  ]);
};

it('groups the words of a phrase', () => {
  expect(runs(makeSentence('行く', 'こと', 'に', 'なった', '。'), [note('ことになった')])).toEqual([
    ['行く'],
    ['ことになった', 'ことになった'],
    ['。'],
  ]);
});

it('takes the first place of a phrase that is there twice', () => {
  expect(runs(makeSentence('兄', 'として', '父', 'として'), [note('として')])).toEqual([
    ['兄'],
    ['として', 'として'],
    ['父として'],
  ]);
});

it('takes a whole word if the phrase begins or ends inside it', () => {
  expect(runs(makeSentence('雨', 'かもしれない', '。'), [note('かもしれ')])).toEqual([
    ['雨'],
    ['かもしれない', 'かもしれ'],
    ['。'],
  ]);
});

/** 急いで as two tokens that are shown as one word. */
const withForm = (...words: string[]): Sentence => {
  const sentence = makeSentence(...words);
  const tokens = sentence.tokens.map((t) =>
    t.surface === '急い' ? { ...t, forms: ['te-form'], endings: 1 } : t,
  );
  return { ...sentence, tokens };
};

it('joins a word with its endings', () => {
  const [run] = grammarRuns(withForm('急い', 'で', '食べる'), []);
  expect(run?.words.map(({ surface, position }) => [surface, position])).toEqual([
    ['急いで', 0],
    ['食べる', 2],
  ]);
});

it('takes the word with its endings if a phrase begins or ends inside it', () => {
  const sentence = withForm('昨日', '急い', 'で', 'いる');
  expect(runs(sentence, [note('でいる')])).toEqual([['昨日'], ['急いでいる', 'でいる']]);
  expect(runs(sentence, [note('昨日急い')])).toEqual([['昨日急いで', '昨日急い'], ['いる']]);
});

it('marks only the part of a word that is in the phrase of a short text', () => {
  const marks = phraseRuns(withForm('急い', 'で', 'いる'), 'でいる').map(({ marked, tokens }) => [
    marked,
    tokens.map(({ surface }) => surface).join(''),
  ]);
  expect(marks).toEqual([
    [false, '急い'],
    [true, 'でいる'],
  ]);
});

it('keeps two notes apart, and gives a shared word both', () => {
  const sentence = makeSentence('会社', 'に', 'よる', 'と');
  expect(runs(sentence, [note('会社'), note('によると')])).toEqual([
    ['会社', '会社'],
    ['によると', 'によると'],
  ]);
  expect(runs(sentence, [note('会社に'), note('によると')])).toEqual([
    ['会社', '会社に'],
    ['に', '会社に', 'によると'],
    ['よると', 'によると'],
  ]);
});

it('ignores notes of other sentences', () => {
  expect(runs(makeSentence('会社', 'に'), [note('会社', 2)])).toEqual([['会社に']]);
});

const clause = (phrase: string, ...words: string[]) => {
  const found = clauseOf(makeSentence(...words), phrase);
  // The words must always join up to the text.
  if (found) expect(found.tokens.map(({ surface }) => surface).join('')).toBe(found.ja);
  return found?.ja;
};

it('takes the clause around a phrase, up to the commas', () => {
  const words = [
    '昨日',
    '、',
    '信号',
    'が',
    '消えた',
    'ため',
    '、',
    '電車',
    'が',
    '止まった',
    '。',
  ];
  expect(clause('消えたため', ...words)).toBe('信号が消えたため');
  expect(clause('止まった', ...words)).toBe('電車が止まった');
  expect(clause('昨日', ...words)).toBe('昨日');
});

it('keeps a phrase with a comma whole', () => {
  const words = ['信号', 'が', '消えた', 'ため', '、', '電車', 'が', '止まった', '。'];
  expect(clause('ため、電車', ...words)).toBe('信号が消えたため、電車が止まった');
});
