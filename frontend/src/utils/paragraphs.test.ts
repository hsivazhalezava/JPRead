import { expect, it } from 'vitest';
import { paragraphStarts } from './paragraphs';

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
