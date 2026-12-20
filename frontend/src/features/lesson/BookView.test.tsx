import { screen } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { expect, it, vi } from 'vitest';
import type { BookLesson } from '../../api/types';
import { accept, makeBook, renderAt } from '../../test/helpers';
import { LessonView } from './LessonView';

const show = (lesson: BookLesson, url = '/') =>
  renderAt(<LessonView lesson={lesson} onLessonChange={vi.fn()} />, url);

const audio = () => screen.getByTestId<HTMLAudioElement>('audio');

it('plays the narration first, then shows the PDF as it is', async () => {
  show(makeBook());
  await userEvent.click(screen.getByRole('button', { name: 'Show lesson details' }));
  expect(screen.getByText(/Tadoku Level 3 \(about N3\)/)).toBeVisible();
  expect(screen.getByText(/CC BY-NC-ND 4.0. Shown unmodified/)).toBeVisible();
  expect(audio()).toHaveAttribute('src', '/api/lessons/run1/book.mp3');
  expect(screen.queryByTitle(/PDF/)).not.toBeInTheDocument();
  const narration = audio();

  await userEvent.click(screen.getByRole('button', { name: 'Next: Read' }));
  expect(screen.getByTitle('眠い町 (PDF)')).toHaveAttribute(
    'src',
    expect.stringContaining('/api/lessons/run1/book.pdf'),
  );
  expect(screen.getByRole('link', { name: 'Open the book in a new tab' })).toHaveAttribute(
    'href',
    '/api/lessons/run1/book.pdf',
  );
  expect(audio()).toBe(narration); // not restarted
});

it('has no step or tool that changes or explains the text', () => {
  show(makeBook(), '/?step=read');
  expect(screen.queryByRole('button', { name: /Translate|Generate audio/ })).toBeNull();
  expect(screen.queryByRole('switch', { name: 'Furigana' })).toBeNull();
  expect(screen.queryByRole('tab', { name: /Glossary/ })).toBeNull();
  expect(screen.queryByRole('radio')).toBeNull();
});

it('can be finished after reading', async () => {
  const stored = accept('put', '/lessons/run1/progress', { status: 'done', last_step: 'read' });
  show(makeBook(), '/?step=read');
  await userEvent.click(screen.getByRole('button', { name: 'Finish lesson' }));
  expect(await screen.findByRole('heading', { name: 'Lesson finished' })).toHaveFocus();
  expect(screen.queryByRole('radio')).not.toBeInTheDocument();
  expect(stored).toEqual([{ step: 'read', finished: true }]);
});
