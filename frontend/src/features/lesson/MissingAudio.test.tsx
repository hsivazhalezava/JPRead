import { render, screen } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { http, HttpResponse } from 'msw';
import { describe, expect, it, vi } from 'vitest';
import type { Lesson } from '../../api/types';
import { accept, makeLesson, server } from '../../test/helpers';
import { MissingAudio, SkippedSentences } from './MissingAudio';
import type { PlayerLayout } from './PlayerFrame';
import { useMakeAudio } from './useMakeAudio';

interface WrapperProps {
  layout: PlayerLayout;
  onLessonChange?: (lesson: Lesson) => void;
  missing?: number[];
}

const Wrapper = ({ layout, onLessonChange = vi.fn(), missing }: WrapperProps) => {
  const makeAudio = useMakeAudio('run1', onLessonChange);
  if (!missing) return <MissingAudio layout={layout} makeAudio={makeAudio} />;
  return (
    <SkippedSentences
      layout={layout}
      makeAudio={makeAudio}
      missing={missing}
      current={missing[0] ?? 1}
    />
  );
};

describe.each(['large', 'bar'] as const)('in the %s layout', (layout) => {
  it('makes the audio and hands over the new lesson', async () => {
    const lesson = makeLesson();
    accept('post', '/lessons/run1/audio', lesson);
    const onLessonChange = vi.fn();
    render(<Wrapper layout={layout} onLessonChange={onLessonChange} />);
    await userEvent.click(screen.getByRole('button', { name: 'Generate audio' }));
    await vi.waitFor(() => expect(onLessonChange).toHaveBeenCalledWith(lesson));
  });

  it('says that the audio is being made', async () => {
    server.use(
      http.post('*/api/lessons/run1/audio', () => new Promise<HttpResponse<null>>(() => undefined)),
    );
    render(<Wrapper layout={layout} />);
    await userEvent.click(screen.getByRole('button', { name: 'Generate audio' }));
    expect(screen.getByText('Making audio...')).toBeVisible();
    expect(screen.getByRole('status')).toHaveTextContent('The player appears');
    expect(screen.queryByRole('button')).not.toBeInTheDocument();
  });

  it('says why when the audio service is still off', async () => {
    accept('post', '/lessons/run1/audio', { detail: 'Audio not made.' }, 503);
    render(<Wrapper layout={layout} />);
    await userEvent.click(screen.getByRole('button', { name: 'Generate audio' }));
    expect(await screen.findByRole('alert')).toHaveTextContent('Audio not made.');
    expect(screen.getByRole('button', { name: 'Try again' })).toBeEnabled();
  });

  it('can fail to make the audio of some sentences too', async () => {
    accept('post', '/lessons/run1/audio', { detail: 'Audio not made.' }, 503);
    render(<Wrapper layout={layout} missing={[2, 3]} />);
    await userEvent.click(screen.getByRole('button', { name: 'Generate missing audio' }));
    expect(await screen.findByRole('alert')).toHaveTextContent('Audio not made.');
    expect(screen.getByRole('button', { name: 'Try again' })).toBeEnabled();
  });
});

it.each([
  { missing: [2], text: 'Sentence 2 has no audio.' },
  { missing: [9, 12], text: 'Sentences 9 and 12 have no audio.' },
  { missing: [1, 2, 3, 4, 5, 6], text: '6 sentences have no audio.' },
])('names the sentences without audio, unless they are many: $text', ({ missing, text }) => {
  render(<Wrapper layout="bar" missing={missing} />);
  expect(screen.getByText(text)).toBeVisible();
});
