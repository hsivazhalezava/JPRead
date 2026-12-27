import { screen } from '@testing-library/react';
import { expect, it } from 'vitest';
import { makeBook, makeLesson, renderAt } from '../../test/helpers';
import { BookHeader, LessonHeader } from './LessonHeader';

it('says the source and date of the lesson', () => {
  renderAt(<LessonHeader lesson={makeLesson({ lesson_date: '2026-12-20' })} />, '/');
  expect(screen.getByText('Wikinews, lesson of 20 December 2026')).toBeVisible();
});

it('says which part it is when the text has several', () => {
  const lesson = makeLesson({ lesson_date: '2026-12-20', part: 2, parts_total: 3 });
  renderAt(<LessonHeader lesson={lesson} />, '/');
  expect(screen.getByText('Wikinews, lesson of 20 December 2026, part 2 of 3')).toBeVisible();
});

it('has Remake lesson, disabled until it is built, but not for a book', () => {
  const { unmount } = renderAt(<LessonHeader lesson={makeLesson()} />, '/');
  expect(screen.getByRole('button', { name: 'Remake lesson' })).toBeDisabled();
  unmount();
  renderAt(<BookHeader lesson={makeBook()} />, '/');
  expect(screen.queryByRole('button', { name: 'Remake lesson' })).not.toBeInTheDocument();
});
