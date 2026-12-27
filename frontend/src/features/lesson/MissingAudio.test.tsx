import { render, screen } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { http, HttpResponse } from 'msw';
import { expect, it, vi } from 'vitest';
import type { Lesson } from '../../api/types';
import { accept, makeLesson, server } from '../../test/helpers';
import { MissingAudio, SkippedSentences } from './MissingAudio';
import { useMakeAudio } from './useMakeAudio';

interface WrapperProps {
  onLessonChange?: (lesson: Lesson) => void;
  onRead?: () => void;
  missing?: number[];
}

const Wrapper = ({ onLessonChange = vi.fn(), onRead = vi.fn(), missing }: WrapperProps) => {
  const makeAudio = useMakeAudio('run1', onLessonChange);
  if (!missing) return <MissingAudio makeAudio={makeAudio} onRead={onRead} />;
  return <SkippedSentences makeAudio={makeAudio} missing={missing} />;
};

const press = (name: string) => userEvent.click(screen.getByRole('button', { name }));

it('makes the audio and hands over the new lesson', async () => {
  const lesson = makeLesson();
  accept('post', '/lessons/run1/audio', lesson);
  const onLessonChange = vi.fn();
  render(<Wrapper onLessonChange={onLessonChange} />);
  await press('Make audio');
  await vi.waitFor(() => expect(onLessonChange).toHaveBeenCalledWith(lesson));
});

it('says that the audio is being made, and leads to Read meanwhile', async () => {
  server.use(
    http.post('*/api/lessons/run1/audio', () => new Promise<HttpResponse<null>>(() => undefined)),
  );
  const onRead = vi.fn();
  render(<Wrapper onRead={onRead} />);
  await press('Make audio');
  expect(screen.getByRole('heading', { name: 'Making audio' })).toBeVisible();
  expect(screen.getByRole('status')).toHaveTextContent('The player appears here');
  expect(screen.queryByRole('button', { name: 'Make audio' })).not.toBeInTheDocument();
  await press('Go to Read');
  expect(onRead).toHaveBeenCalledOnce();
});

it('says what was kept, and why, when the audio could not be made', async () => {
  accept('post', '/lessons/run1/audio', { detail: 'Audio not made.' }, 503);
  render(<Wrapper />);
  await press('Make audio');
  const alert = await screen.findByRole('alert');
  expect(alert).toHaveTextContent('The lesson text is kept.');
  expect(alert).toHaveTextContent('Audio not made.');
  expect(screen.getByRole('button', { name: 'Try again' })).toBeEnabled();
  expect(screen.getByRole('button', { name: 'Go to Read' })).toBeEnabled();
});

it('can fail to make the audio of some sentences too', async () => {
  accept('post', '/lessons/run1/audio', { detail: 'Audio not made.' }, 503);
  render(<Wrapper missing={[2, 3]} />);
  await press('Make the missing audio');
  expect(await screen.findByRole('alert')).toHaveTextContent('Audio not made.');
  expect(screen.getByRole('button', { name: 'Try again' })).toBeEnabled();
});

it.each([
  { missing: [2], text: 'Sentence 2 has no audio.' },
  { missing: [9, 12], text: 'Sentences 9 and 12 have no audio.' },
  { missing: [1, 2, 3, 4, 5, 6], text: '6 sentences have no audio.' },
])('names the sentences without audio, unless they are many: $text', ({ missing, text }) => {
  render(<Wrapper missing={missing} />);
  expect(screen.getByText(text)).toBeVisible();
});
