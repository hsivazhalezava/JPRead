export const API_ROOT = '/api';

const RUNS = '/runs';
const LESSONS = '/lessons';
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
  lessonAudio: (id: string) => `${lesson(id)}/audio`,
  runs: RUNS,
  unfinishedRuns: `${RUNS}/unfinished`,
  run,
  runEvents: (id: string) => `${run(id)}/events`,
  making: (id: string) => `${run(id)}/making`,
};
