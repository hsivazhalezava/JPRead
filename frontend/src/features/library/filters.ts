import {
  Source,
  type LessonStatus,
  type LessonSummary,
  type UnfinishedLesson,
} from '../../api/types';
import { bookJlpt, bookLevel } from '../../utils/format';
import { matches } from '../../utils/search';

export interface Filters {
  query: string;
  source: string;
  level: string; // as from filterLevel
  status: string;
}

export const NO_FILTERS: Filters = { query: '', source: '', level: '', status: '' };

export const STATUS_NAMES: Record<LessonStatus, string> = {
  new: 'New',
  started: 'Started',
  done: 'Done',
};

type Levels = Pick<LessonSummary, 'book_level' | 'estimated_level' | 'target_level'>;

/** The level the table shows. */
export const levelOf = (lesson: Levels): string => {
  if (lesson.book_level !== null) {
    const jlpt = bookJlpt(lesson.book_level);
    return jlpt ? `about ${jlpt}` : bookLevel(lesson.book_level);
  }
  if (lesson.estimated_level) return `about ${lesson.estimated_level}`;
  return `aimed at ${lesson.target_level}`;
};

/** Of a lesson that stopped before it was made. The run of a book has none. */
export const stoppedLevelOf = ({ run }: UnfinishedLesson): string | null => {
  return run.source === Source.TADOKU ? null : `aimed at ${run.target_level}`;
};

/** For a narrow column: "~N3" for about N3, and "N3" for a level that was only aimed at. */
export const shortLevel = (level: string): string => {
  return level.replace(/^(aimed at|Tadoku) /, '').replace('about ', '~');
};

/** One choice for both, so that "about N3" also finds what is aimed at N3. */
const filterLevel = (level: string): string => level.replace('aimed at', 'about');

/** Higher is easier: the N number, halfway for a range such as N3-N2. A level with none is easiest. */
const ease = (level: string): number => {
  const numbers = [...level.matchAll(/N(\d)/g)].map((match) => Number(match[1]));
  if (numbers.length === 0) return Infinity;
  return numbers.reduce((sum, n) => sum + n, 0) / numbers.length;
};

/** The levels there are lessons of, easy ones first. */
export const levelsOf = (lessons: Levels[], stopped: UnfinishedLesson[]): string[] => {
  const levels = [...lessons.map(levelOf), ...stopped.map(stoppedLevelOf)];
  const known = levels.filter((level) => level !== null);
  return [...new Set(known.map(filterLevel))].sort(
    (a, b) => ease(b) - ease(a) || a.localeCompare(b),
  );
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
      isOrAny(filters.level, filterLevel(levelOf(lesson))) &&
      isOrAny(filters.status, lesson.status),
  );
};

/** None if a status is chosen: those are only of finished lessons. */
export const applyToStopped = (
  stopped: UnfinishedLesson[],
  filters: Filters,
): UnfinishedLesson[] => {
  if (filters.status !== '') return [];
  return stopped.filter(
    (lesson) =>
      matches(filters.query, lesson.title ?? '') &&
      isOrAny(filters.source, lesson.run.source) &&
      isOrAny(filters.level, filterLevel(stoppedLevelOf(lesson) ?? '')),
  );
};
