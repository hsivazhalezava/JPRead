import { fireEvent, render, screen } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { useState } from 'react';
import { expect, it, vi } from 'vitest';
import { makeSentences } from '../../test/helpers';
import { Player } from './Player';

const Wrapper = () => {
  const [current, setCurrent] = useState(0);
  return (
    <>
      <input aria-label="Other field" />
      <Player
        sentences={makeSentences()}
        current={current}
        onCurrentChange={setCurrent}
        credit="VOICEVOX:剣崎雌雄"
      />
    </>
  );
};

const audio = () => screen.getByTestId<HTMLAudioElement>('audio');
const timesPlayed = () => vi.mocked(HTMLMediaElement.prototype).play.mock.calls.length;

it('plays every sentence, then goes back to the start', async () => {
  render(<Wrapper />);
  expect(screen.getByText('VOICEVOX:剣崎雌雄')).toBeVisible();
  await userEvent.click(screen.getByRole('button', { name: 'Play' }));
  expect(timesPlayed()).toBe(1);

  fireEvent.ended(audio());
  expect(screen.getByText('Sentence 2 of 2')).toBeVisible();
  expect(screen.getByText('Check reading')).toBeVisible();
  expect(audio()).toHaveAttribute('src', '/api/audio/2.wav');
  expect(timesPlayed()).toBe(2);

  fireEvent.ended(audio());
  expect(screen.getByText('Sentence 1 of 2')).toBeVisible();
  expect(screen.getByRole('button', { name: 'Play' })).toBeVisible();
});

it('stops after each sentence in the one-sentence mode', async () => {
  render(<Wrapper />);
  await userEvent.click(screen.getByRole('checkbox', { name: 'Stop after each sentence' }));
  await userEvent.click(screen.getByRole('button', { name: 'Play' }));
  fireEvent.ended(audio());
  expect(screen.getByText('Sentence 1 of 2')).toBeVisible();
  expect(screen.getByRole('button', { name: 'Play' })).toBeVisible();
});

it('works from the keyboard, but not while the learner types', async () => {
  render(<Wrapper />);
  await userEvent.keyboard(' ');
  expect(screen.getByRole('button', { name: 'Pause' })).toBeVisible();
  await userEvent.keyboard('{ArrowRight}');
  expect(screen.getByText('Sentence 2 of 2')).toBeVisible();
  await userEvent.keyboard('{ArrowLeft}');
  expect(screen.getByText('Sentence 1 of 2')).toBeVisible();
  await userEvent.keyboard('{ArrowRight}');
  await userEvent.keyboard('-');
  expect(audio().playbackRate).toBe(0.75);
  await userEvent.keyboard('++');
  expect(audio().playbackRate).toBe(1.25);

  await userEvent.click(screen.getByRole('textbox'));
  await userEvent.keyboard(' -{ArrowLeft}');
  expect(screen.getByText('Sentence 2 of 2')).toBeVisible();
  expect(screen.getByRole('button', { name: 'Pause' })).toBeVisible();
  expect(audio().playbackRate).toBe(1.25);
});

it('keeps the pitch when the speed changes', async () => {
  render(<Wrapper />);
  await userEvent.click(screen.getByRole('button', { name: '0.75x' }));
  expect(screen.getByRole('button', { name: '0.75x' })).toHaveAttribute('aria-pressed', 'true');
  expect(audio().preservesPitch).toBe(true);
  expect(audio().defaultPlaybackRate).toBe(0.75);
});

it('plays with Space after a click on another control', async () => {
  render(<Wrapper />);
  const single = screen.getByRole('checkbox');
  await userEvent.click(single);
  await userEvent.keyboard(' ');
  expect(screen.getByRole('button', { name: 'Pause' })).toBeVisible();
  expect(single).toBeChecked();
  await userEvent.keyboard('{ArrowRight}');
  expect(screen.getByText('Sentence 2 of 2')).toBeVisible();

  await userEvent.click(screen.getByRole('button', { name: '1.25x' }));
  await userEvent.keyboard(' ');
  expect(screen.getByRole('button', { name: 'Play' })).toBeVisible();
});

it('leaves Space to the focused control for someone who uses Tab', async () => {
  render(<Wrapper />);
  await userEvent.click(screen.getByRole('textbox'));
  await userEvent.tab(); // Play: Previous is disabled on the first sentence
  await userEvent.tab(); // Next sentence
  await userEvent.keyboard(' ');
  expect(screen.getByText('Sentence 2 of 2')).toBeVisible();
  expect(screen.getByRole('button', { name: 'Play' })).toBeVisible();
});
