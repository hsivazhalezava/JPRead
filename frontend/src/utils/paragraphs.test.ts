import { expect, it } from 'vitest';
import { paragraphRows, paragraphStarts, sentenceParagraphs, textParagraphs } from './paragraphs';

const starts = (text: string, ...sentences: string[]) => [
  ...paragraphStarts(
    text,
    sentences.map((ja) => ({ ja })),
  ),
];

it('finds where paragraphs start, also when a sentence is repeated', () => {
  expect(starts('雨。雨。\n\n雨。風。', '雨。', '雨。', '雨。', '風。')).toEqual([0, 2]);
});

it('takes a single line break as a new line only, and ignores a sentence it cannot find', () => {
  expect(starts('雨。\n風。\n\n雪。', '雨。', '風。', 'ない。', '雪。')).toEqual([0, 3]);
});

it('groups the sentences by paragraph and keeps line breaks', () => {
  const sentences = ['雨。', '風。', '雪。'].map((ja) => ({ ja }));
  const groups = sentenceParagraphs('雨。\n風。\n\n雪。', sentences);
  expect(groups.map((g) => g.map((s) => [s.sentence.ja, s.position, s.newLine]))).toEqual([
    [
      ['雨。', 0, false],
      ['風。', 1, true],
    ],
    [['雪。', 2, false]],
  ]);
});

it('splits a text at its empty lines', () => {
  expect(textParagraphs('雨。\n風。\n \n雪。\n')).toEqual(['雨。\n風。', '雪。']);
});

it('puts paragraphs side by side only if there are as many of them', () => {
  expect(paragraphRows(['a', 'b'], ['A', 'B'])).toEqual([
    { left: ['a'], right: ['A'] },
    { left: ['b'], right: ['B'] },
  ]);
  expect(paragraphRows(['a', 'b'], ['A'])).toEqual([{ left: ['a', 'b'], right: ['A'] }]);
});
