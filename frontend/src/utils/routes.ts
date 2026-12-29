import { generatePath } from 'react-router';

/** The app's own addresses, as patterns for the router. */
export const AppRoute = {
  TODAY: '/',
  LIBRARY: '/library',
  WORDS: '/words',
  LESSON: '/lessons/:lessonId',
  MAKING: '/runs/:runId',
  SETTINGS: '/settings',
} as const;

export const lessonRoute = (lessonId: string): string => {
  return generatePath(AppRoute.LESSON, { lessonId });
};

/** Today, with the choice of source although there is a lesson. */
export const NEW_LESSON_PARAM = 'new';
export const newLessonRoute = `${AppRoute.TODAY}?${NEW_LESSON_PARAM}=1`;

/** The Library, with the stopped lessons not collapsed. */
export const STOPPED_PARAM = 'stopped';
export const stoppedLessonsRoute = `${AppRoute.LIBRARY}?${STOPPED_PARAM}=1`;

export const makingRoute = (runId: string): string => {
  return generatePath(AppRoute.MAKING, { runId });
};
