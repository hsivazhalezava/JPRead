import { expect, it } from 'vitest';
import type { GrammarNote, Sentence } from '../../api/types';
import { clauseOf, grammarRuns } from './grammarMarks';

const makeSentence = (...words: string[]): Sentence => ({
  index: 3,
  ja: words.join(''),
  tokens: words.map((surface) => ({
    surface,
    dictionary_form: surface,
    reading: surface,
    level: null,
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
    run.tokens.map(({ token }) => token.surface).join(''),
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

it('ignores notes of other sentences and phrases that are not there', () => {
  expect(runs(makeSentence('会社', 'に'), [note('会社', 2), note('電車')])).toEqual([['会社に']]);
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

it('has no clause for a phrase that is not there', () => {
  expect(clause('電車', '会社', 'に')).toBeUndefined();
});
