import type { LessonStatus, LessonSummary } from '../../api/types';
import { bookJlpt, bookLevel } from '../../utils/format';
import { matches } from '../../utils/search';

export interface Filters {
  query: string;
  source: string;
  level: string; // as from levelOf
  status: string;
}

export const NO_FILTERS: Filters = { query: '', source: '', level: '', status: '' };

export const STATUS_NAMES: Record<LessonStatus, string> = {
  new: 'New',
  started: 'Started',
  done: 'Done',
};

type Levels = Pick<LessonSummary, 'book_level' | 'estimated_level' | 'target_level'>;

/** The level the table shows, and the one to filter by. */
export const levelOf = (lesson: Levels): string => {
  if (lesson.book_level !== null) {
    const jlpt = bookJlpt(lesson.book_level);
    return jlpt ? `about ${jlpt}` : bookLevel(lesson.book_level);
  }
  if (lesson.estimated_level) return `about ${lesson.estimated_level}`;
  return `aimed at ${lesson.target_level}`;
};

/** Higher is easier: the N number, halfway for a range such as N3-N2. A level with none is easiest. */
const ease = (level: string): number => {
  const numbers = [...level.matchAll(/N(\d)/g)].map((match) => Number(match[1]));
  if (numbers.length === 0) return Infinity;
  return numbers.reduce((sum, n) => sum + n, 0) / numbers.length;
};

/** The levels there are lessons of, easy ones first. */
export const levelsOf = (lessons: Levels[]): string[] => {
  return [...new Set(lessons.map(levelOf))].sort((a, b) => ease(b) - ease(a) || a.localeCompare(b));
};

export const isFiltered = (filters: Filters): boolean => {
  return Object.values(filters).some((value: string) => value.trim() !== '');
};

const isOrAny = (wanted: string, value: string): boolean => wanted === '' || wanted === value;

export const applyFilters = (lessons: LessonSummary[], filters: Filters): LessonSummary[] => {
  return lessons.filter(
    (lesson) =>
      matches(filters.query, lesson.title) &&
      isOrAny(filters.source, lesson.source) &&
      isOrAny(filters.level, levelOf(lesson)) &&
      isOrAny(filters.status, lesson.status),
  );
};
