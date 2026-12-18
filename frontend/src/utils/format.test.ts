import { describe, expect, it } from 'vitest';
import { count, formatDate, percent, yearsBefore } from './format';

describe('format', () => {
  it('keeps a calendar date on its day in every timezone', () => {
    expect(formatDate('2011-03-12')).toBe('12 March 2011');
  });

  it('counts whole years only', () => {
    expect(yearsBefore('2011-03-12', '2026-03-11')).toBe('14 years ago');
    expect(yearsBefore('2011-03-12', '2026-03-12')).toBe('15 years ago');
    expect(yearsBefore('2025-01-01', '2026-06-01')).toBe('1 year ago');
    expect(yearsBefore('2026-01-01', '2026-06-01')).toBe('less than a year ago');
  });

  it('formats shares and counts', () => {
    expect(percent(0.9444)).toBe('94%');
    expect(count(1, 'draft')).toBe('1 draft');
    expect(count(0, 'draft')).toBe('0 drafts');
  });
});
