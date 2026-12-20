import { expect, it } from 'vitest';
import { makeSpreads, spreadLabel } from './spreads';

it('shows the cover alone, then two pages at a time', () => {
  expect(makeSpreads(0)).toEqual([]);
  expect(makeSpreads(1)).toEqual([[1]]);
  expect(makeSpreads(4)).toEqual([[1], [2, 3], [4]]);
  expect(makeSpreads(5)).toEqual([[1], [2, 3], [4, 5]]);
});

it('names the pages', () => {
  expect(spreadLabel([1], 14)).toBe('Page 1 of 14');
  expect(spreadLabel([2, 3], 14)).toBe('Pages 2-3 of 14');
});
