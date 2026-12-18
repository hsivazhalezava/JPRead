import { render, screen } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { expect, it, vi } from 'vitest';
import { accept, makeLesson } from '../../test/helpers';
import { MissingAudio } from './MissingAudio';

it('makes the audio and hands over the new lesson', async () => {
  const lesson = makeLesson();
  accept('post', '/lessons/run1/audio', lesson);
  const onLessonChange = vi.fn();
  render(<MissingAudio lessonId="run1" partial={false} onLessonChange={onLessonChange} />);
  await userEvent.click(screen.getByRole('button', { name: 'Generate audio' }));
  await vi.waitFor(() => expect(onLessonChange).toHaveBeenCalledWith(lesson));
});

it('says why when the audio service is still off', async () => {
  accept('post', '/lessons/run1/audio', { detail: 'Audio not made.' }, 503);
  render(<MissingAudio lessonId="run1" partial={false} onLessonChange={vi.fn()} />);
  await userEvent.click(screen.getByRole('button', { name: 'Generate audio' }));
  expect(await screen.findByRole('alert')).toHaveTextContent('Audio not made.');
  expect(screen.getByRole('button', { name: 'Generate audio' })).toBeEnabled();
});

it('says when only some sentences have audio', () => {
  render(<MissingAudio lessonId="run1" partial onLessonChange={vi.fn()} />);
  expect(screen.getByText(/Some sentences have no audio/)).toBeVisible();
});
