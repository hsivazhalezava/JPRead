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

export const makingRoute = (runId: string): string => {
  return generatePath(AppRoute.MAKING, { runId });
};
