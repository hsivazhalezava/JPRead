import { screen, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { expect, it, vi } from 'vitest';
import type { Lesson } from '../../api/types';
import { makeLesson, makeSentences, renderAt } from '../../test/helpers';
import { LessonView } from './LessonView';

const show = (lesson: Lesson, url = '/') =>
  renderAt(<LessonView lesson={lesson} onLessonChange={vi.fn()} />, url);

it('hides the text in Listen and shows where the article comes from', () => {
  show(makeLesson());
  expect(screen.getByRole('region', { name: 'Player' })).toBeVisible();
  expect(screen.queryByText('発表')).not.toBeInTheDocument();
  expect(screen.getByText(/Originally published 12 March 2011 \(15 years ago\)/)).toBeVisible();
  expect(screen.getByText(/CC BY 4.0/)).toBeVisible();
  expect(screen.getByRole('link', { name: 'How it was made' })).toHaveAttribute(
    'href',
    '/runs/run1',
  );
});

it('keeps the translations when moving between steps', async () => {
  show(makeLesson(), '/?step=translate');
  await userEvent.type(screen.getByLabelText('Your translation of sentence 1'), 'A company.');
  expect(screen.queryByText(/made an announcement/)).not.toBeInTheDocument();
  await userEvent.click(screen.getByRole('button', { name: 'Reveal reference for sentence 1' }));
  expect(screen.getByText(/made an announcement/)).toBeVisible();
  expect(screen.queryByText(/A train/)).not.toBeInTheDocument();

  await userEvent.click(screen.getByRole('button', { name: '2. Read' }));
  expect(screen.getByRole('heading', { name: 'Glossary' })).toBeVisible();
  await userEvent.click(screen.getByRole('button', { name: 'Next: Translate' }));
  expect(screen.getByLabelText('Your translation of sentence 1')).toHaveValue('A company.');

  await userEvent.click(screen.getByRole('button', { name: 'Submit and reveal all' }));
  expect(screen.getByText(/A train/)).toBeVisible();
});

it('hides and shows the furigana in Read and in Translate', async () => {
  show(makeLesson(), '/?step=read');
  const furigana = (step: string) =>
    within(screen.getByRole('region', { name: step })).getAllByText('かいしゃ')[0];
  expect(furigana('Read')).toBeVisible();

  await userEvent.click(screen.getByRole('checkbox', { name: 'Furigana' }));
  expect(furigana('Read')).not.toBeVisible();
  await userEvent.click(screen.getByRole('button', { name: '3. Translate' }));
  expect(furigana('Translate')).not.toBeVisible();

  await userEvent.click(screen.getByRole('button', { name: '2. Read' }));
  await userEvent.click(screen.getByRole('checkbox', { name: 'Furigana' }));
  expect(furigana('Read')).toBeVisible();
});

it('offers to make the audio when there is none, and marks no sentence', () => {
  const lesson = makeLesson({ sentences: makeSentences(false), voice_credit: null });
  const { container } = show(lesson, '/?step=read');
  expect(screen.getByRole('button', { name: 'Generate audio' })).toBeVisible();
  expect(container.querySelector('p [aria-current]')).toBeNull();
});

it('still has the translations after leaving the lesson, and only in that lesson', async () => {
  const { unmount } = show(makeLesson(), '/?step=translate');
  await userEvent.type(screen.getByLabelText('Your translation of sentence 1'), 'A company.');
  await userEvent.click(screen.getByRole('button', { name: 'Reveal reference for sentence 1' }));
  unmount();

  const again = show(makeLesson(), '/?step=translate');
  expect(screen.getByLabelText('Your translation of sentence 1')).toHaveValue('A company.');
  expect(screen.getByText(/made an announcement/)).toBeVisible();
  again.unmount();

  show(makeLesson({ id: 'run2' }), '/?step=translate');
  expect(screen.getByLabelText('Your translation of sentence 1')).toHaveValue('');
});

it('offers to finish the audio when only some sentences have it', () => {
  const [first, ...rest] = makeSentences();
  if (!first) throw new Error('no sentences');
  show(makeLesson({ sentences: [first, ...rest.map((s) => ({ ...s, audio_url: null }))] }));
  expect(screen.getByText(/Some sentences have no audio/)).toBeVisible();
  expect(screen.getByRole('button', { name: 'Generate audio' })).toBeVisible();
});
