import { expect, it } from 'vitest';
import { makeSummary } from '../../test/helpers';
import { applyFilters, levelsOf, NO_FILTERS, shortLevel } from './filters';

const book = { source: 'tadoku', target_level: null, estimated_level: null } as const;
const LESSONS = [
  makeSummary({ id: 'a', title: '新しい電車', status: 'done' }),
  makeSummary({ id: 'b', title: '駅', estimated_level: 'N2' }),
  makeSummary({ id: 'c', title: '町', estimated_level: null, target_level: 'N1' }),
  makeSummary({ ...book, id: 'd', title: '電車の本', book_level: 2 }),
];

const ids = (filters: object) =>
  applyFilters(LESSONS, { ...NO_FILTERS, ...filters }).map((lesson) => lesson.id);

it('combines the search with the filters', () => {
  expect(ids({})).toEqual(['a', 'b', 'c', 'd']);
  expect(ids({ query: '電車' })).toEqual(['a', 'd']);
  expect(ids({ query: '電車', source: 'tadoku' })).toEqual(['d']);
  expect(ids({ status: 'done' })).toEqual(['a']);
  expect(ids({ level: 'about N2' })).toEqual(['b']); // what the table shows, not the target
});

it('offers only levels that some lesson has', () => {
  expect(levelsOf(LESSONS, [])).toEqual([
    'about N4', // the book
    'about N3',
    'about N2',
    'about N1',
  ]);
});

it('lists the levels from easy to hard', () => {
  const books = [4, 0, 5, 1].map((level) => makeSummary({ ...book, book_level: level }));
  expect(levelsOf([...LESSONS, ...books], [])).toEqual([
    'Tadoku Level 0',
    'about N5',
    'about N4',
    'about N3',
    'about N3-N2',
    'about N2',
    'about N2-N1',
    'about N1',
  ]);
});

it.each([
  ['about N3-N2', '~N3-N2'],
  ['aimed at N3', 'N3'],
  ['Tadoku Level 0', 'Level 0'],
])('shortens %s to %s', (level, short) => {
  expect(shortLevel(level)).toBe(short);
});
