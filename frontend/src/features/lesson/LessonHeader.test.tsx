import { screen } from '@testing-library/react';
import { expect, it, vi } from 'vitest';
import type { TextLesson } from '../../api/types';
import { makeBook, makeLesson, renderAt } from '../../test/helpers';
import { BookHeader, LessonHeader } from './LessonHeader';

const show = (lesson: TextLesson) =>
  renderAt(<LessonHeader lesson={lesson} onRemakeStarted={vi.fn()} />, '/');

it('says the source and date of the lesson', () => {
  show(makeLesson({ lesson_date: '2026-12-20' }));
  expect(screen.getByText('Wikinews, lesson of 20 December 2026')).toBeVisible();
});

it('says which part it is when the text has several', () => {
  const lesson = makeLesson({ lesson_date: '2026-12-20', part: 2, parts_total: 3 });
  show(lesson);
  expect(screen.getByText('Wikinews, lesson of 20 December 2026, part 2 of 3')).toBeVisible();
});

it('offers a remake, but not of a book', () => {
  const { unmount } = show(makeLesson());
  expect(screen.getByRole('button', { name: 'Remake lesson' })).toBeEnabled();
  unmount();
  renderAt(<BookHeader lesson={makeBook()} />, '/');
  expect(screen.queryByRole('button', { name: 'Remake lesson' })).not.toBeInTheDocument();
});

it('marks a lesson that was replaced, and links to the newer one instead', () => {
  show(makeLesson({ newer_id: 'run2' }));
  expect(screen.getByRole('list', { name: 'Labels' })).toHaveTextContent('Outdated');
  expect(screen.getByRole('link', { name: 'Open the newer lesson' })).toHaveAttribute(
    'href',
    '/lessons/run2',
  );
  expect(screen.queryByRole('button', { name: 'Remake lesson' })).not.toBeInTheDocument();
});
