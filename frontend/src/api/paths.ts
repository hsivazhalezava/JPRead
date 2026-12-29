export const API_ROOT = '/api';

const RUNS = '/runs';
const LESSONS = '/lessons';
const WORDS = '/words';
const KNOWN_WORDS = '/known_words';
const KNOWN_GRAMMAR = '/known_grammar';
const run = (id: string) => `${RUNS}/${encodeURIComponent(id)}`;
const lesson = (id: string) => `${LESSONS}/${encodeURIComponent(id)}`;

/** Paths below API_ROOT, as in backend/digest/api/routes.py. */
export const apiPaths = {
  status: '/status',
  settings: '/settings',
  meanings: '/meanings',
  lessons: LESSONS,
  today: `${LESSONS}/today`,
  lesson,
  lessonDeletion: (id: string, offerAgain: boolean) => `${lesson(id)}?offer_again=${offerAgain}`,
  lessonRemake: (id: string) => `${lesson(id)}/remake`,
  lessonAudio: (id: string) => `${lesson(id)}/audio`,
  lessonProgress: (id: string) => `${lesson(id)}/progress`,
  lessonRating: (id: string) => `${lesson(id)}/rating`,
  lessonKnownGrammar: (id: string) => `${lesson(id)}/known_grammar`,
  coachFeedback: (id: string) => `${lesson(id)}/coach_feedback`,
  words: WORDS,
  word: (id: number) => `${WORDS}/${id}`,
  wordsExport: `${WORDS}/export.csv`,
  knownWords: KNOWN_WORDS,
  knownWord: (id: number) => `${KNOWN_WORDS}/${id}`,
  knownGrammar: KNOWN_GRAMMAR,
  knownPattern: (id: number) => `${KNOWN_GRAMMAR}/${id}`,
  undo: '/undo',
  paste: '/paste',
  runs: RUNS,
  unfinishedRuns: `${RUNS}/unfinished`,
  run,
  runEvents: (id: string) => `${run(id)}/events`,
  making: (id: string) => `${run(id)}/making`,
};
