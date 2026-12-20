import { screen } from '@testing-library/react';
import { expect, it } from 'vitest';
import { makeLesson, renderAt } from '../../test/helpers';
import { LessonHeader } from './LessonHeader';

it('says the source and date of the lesson', () => {
  renderAt(<LessonHeader lesson={makeLesson({ lesson_date: '2026-12-20' })} />, '/');
  expect(screen.getByText('Wikinews, lesson of 20 December 2026')).toBeVisible();
});

it('says which part it is when the text has several', () => {
  const lesson = makeLesson({ lesson_date: '2026-12-20', part: 2, parts_total: 3 });
  renderAt(<LessonHeader lesson={lesson} />, '/');
  expect(screen.getByText('Wikinews, lesson of 20 December 2026, part 2 of 3')).toBeVisible();
});
