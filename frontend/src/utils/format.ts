import { RUN_SOURCES, RunStatus, Source, type UnfinishedRun } from '../api/types';

const SOURCES: Record<Source, string> = {
  [Source.WIKINEWS]: 'Wikinews',
  [Source.SCP_JP]: 'SCP Foundation Japan',
  [Source.TADOKU]: 'Tadoku',
  [Source.PASTE]: 'Pasted text',
};

export const sourceLabel = (source: Source): string => {
  return SOURCES[source];
};

/** A run stores its source as plain text, which may be one the app no longer has. */
export const runSourceLabel = (name: string): string => {
  const source = RUN_SOURCES.find((s) => s === name);
  return source ? sourceLabel(source) : name;
};

/** Of the link to the text a lesson was made from. */
export const originalLabel = (source: string): string => {
  return `Original text on ${runSourceLabel(source)}`;
};

/** Of the button that continues a stopped run. A failed one may start over. */
export const resumeLabel = (status: UnfinishedRun['status']): string => {
  return status === RunStatus.FAILED ? 'Try again' : 'Resume';
};

// From https://tadoku.org/japanese/levels/. It gives none for level 0.
const BOOK_JLPT = [null, 'N5', 'N4', 'N3', 'N3-N2', 'N2-N1'];

/** The JLPT level that Tadoku gives for its own level. Level 0 has none. */
export const bookJlpt = (level: number): string | null => BOOK_JLPT[level] ?? null;

/** Tadoku's own level, with the JLPT level that Tadoku gives for it. */
export const bookLevel = (level: number): string => {
  const jlpt = bookJlpt(level);
  return `Tadoku Level ${level}${jlpt ? ` (about ${jlpt})` : ''}`;
};

/** A calendar date from the API, such as 2011-03-12. */
export const formatDate = (iso: string): string => {
  return new Intl.DateTimeFormat('en-GB', { dateStyle: 'long', timeZone: 'UTC' }).format(
    new Date(iso),
  );
};

/** For lists, such as 12 Mar 2011. */
export const formatShortDate = (iso: string): string => {
  return new Intl.DateTimeFormat('en-GB', { dateStyle: 'medium', timeZone: 'UTC' }).format(
    new Date(iso),
  );
};

/** For the day a lesson is made, such as Sunday 20 December. */
export const formatDay = (iso: string): string => {
  return new Intl.DateTimeFormat('en-GB', {
    weekday: 'long',
    day: 'numeric',
    month: 'long',
    timeZone: 'UTC',
  }).format(new Date(iso));
};

/** A moment, in the browser's timezone. */
export const formatDateTime = (iso: string): string => {
  return new Intl.DateTimeFormat('en-GB', {
    weekday: 'short',
    day: 'numeric',
    month: 'short',
    hour: '2-digit',
    minute: '2-digit',
  }).format(new Date(iso));
};

/** How long before `to` the date `from` was, in whole years. Both are calendar dates. */
export const yearsBefore = (from: string, to: string): string => {
  const [a, b] = [new Date(from), new Date(to)];
  let years = b.getUTCFullYear() - a.getUTCFullYear();
  const monthDay = (d: Date) => d.getUTCMonth() * 100 + d.getUTCDate();
  if (monthDay(b) < monthDay(a)) years -= 1;
  if (years < 1) return 'less than a year ago';
  return years === 1 ? '1 year ago' : `${years} years ago`;
};

/** Japanese words in a row. */
export const joinWords = (words: string[]): string => {
  return words.join('、');
};

export const euros = (amount: number): string => {
  return new Intl.NumberFormat('en-GB', { style: 'currency', currency: 'EUR' }).format(amount);
};

export const percent = (share: number): string => {
  return `${Math.round(share * 100)}%`;
};

/** With commas: 47,600. */
export const formatNumber = (n: number): string => {
  return new Intl.NumberFormat('en-GB').format(n);
};

/** A time in a recording, such as 4:51. */
export const clock = (time: number): string => {
  const whole = Math.floor(time);
  return `${Math.floor(whole / 60)}:${String(whole % 60).padStart(2, '0')}`;
};

export const seconds = (ms: number): string => {
  return `${(ms / 1000).toFixed(1)} s`;
};

export const count = (n: number, noun: string): string => {
  return `${n} ${noun}${n === 1 ? '' : 's'}`;
};
