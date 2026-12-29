import { fireEvent, render, screen } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { useState } from 'react';
import { expect, it, vi } from 'vitest';
import type { Sentence } from '../../api/types';
import { makeSentences, instance } from '../../test/helpers';
import { Player } from './Player';
import type { PlayerLayout } from './PlayerFrame';

interface WrapperProps {
  sentences?: Sentence[];
  layout?: PlayerLayout;
}

const Wrapper = ({ sentences = makeSentences(), layout = 'large' }: WrapperProps) => {
  const [current, setCurrent] = useState(0);
  return (
    <>
      <input aria-label="Other field" />
      <Player
        layout={layout}
        text="会社が発表。電車。"
        sentences={sentences}
        current={current}
        onCurrentChange={setCurrent}
        credit="VOICEVOX:剣崎雌雄"
        makeAudio={{ busy: false, error: null, make: vi.fn() }}
      />
    </>
  );
};

/** Sentences of which only these numbers have audio. */
const withAudio = (total: number, ...numbers: number[]): Sentence[] =>
  Array.from({ length: total }, (_, i) => ({
    index: i + 1,
    ja: `${i + 1}。`,
    tokens: [],
    en: null,
    audio_url: numbers.includes(i + 1) ? `/api/audio/${i + 1}.wav` : null,
    check_reading: false,
  }));

const expectSentence = (number: number, total = 2) =>
  expect(screen.getByRole('slider', { name: 'Position' })).toHaveAttribute(
    'aria-valuetext',
    `Sentence ${number} of ${total}`,
  );

const audio = () => instance(screen.getByTestId('audio'), HTMLAudioElement);
const timesPlayed = () => vi.mocked(HTMLMediaElement.prototype).play.mock.calls.length;

it('plays every sentence, then goes back to the start', async () => {
  render(<Wrapper />);
  expect(screen.getByText('VOICEVOX:剣崎雌雄')).toBeVisible();
  await userEvent.click(screen.getByRole('button', { name: 'Play' }));
  expect(timesPlayed()).toBe(1);

  fireEvent.ended(audio());
  expectSentence(2);
  expect(audio()).toHaveAttribute('src', '/api/audio/2.wav');
  expect(timesPlayed()).toBe(2);

  fireEvent.ended(audio());
  expectSentence(1);
  expect(screen.getByRole('button', { name: 'Play' })).toBeVisible();
});

it('stops after each sentence in the one-sentence mode', async () => {
  render(<Wrapper />);
  await userEvent.click(screen.getByRole('button', { name: 'One sentence' }));
  await userEvent.click(screen.getByRole('button', { name: 'Play' }));
  fireEvent.ended(audio());
  expectSentence(1);
  expect(screen.getByRole('button', { name: 'Play' })).toBeVisible();
});

it('works from the keyboard, but not while the learner types', async () => {
  render(<Wrapper />);
  await userEvent.keyboard(' ');
  expect(screen.getByRole('button', { name: 'Pause' })).toBeVisible();
  await userEvent.keyboard('{ArrowRight}');
  expectSentence(2);
  await userEvent.keyboard('{ArrowLeft}');
  expectSentence(1);
  await userEvent.keyboard('{ArrowRight}');
  await userEvent.keyboard('-');
  expect(audio().playbackRate).toBe(0.75);
  await userEvent.keyboard('++');
  expect(audio().playbackRate).toBe(1.25);

  await userEvent.click(screen.getByRole('textbox', { name: 'Other field' }));
  await userEvent.keyboard(' -{ArrowLeft}');
  expectSentence(2);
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
  const single = screen.getByRole('button', { name: 'One sentence' });
  await userEvent.click(single);
  await userEvent.keyboard(' ');
  expect(screen.getByRole('button', { name: 'Pause' })).toBeVisible();
  expect(single).toHaveAttribute('aria-pressed', 'true');
  await userEvent.keyboard('{ArrowRight}');
  expectSentence(2);

  await userEvent.click(screen.getByRole('button', { name: '1.25x' }));
  await userEvent.keyboard(' ');
  expect(screen.getByRole('button', { name: 'Play' })).toBeVisible();
});

it('leaves Space to the focused control for someone who uses Tab', async () => {
  render(<Wrapper />);
  await userEvent.click(screen.getByRole('textbox', { name: 'Other field' }));
  await userEvent.tab(); // Go to sentence
  await userEvent.tab(); // Position
  await userEvent.tab(); // Speed, three buttons
  await userEvent.tab();
  await userEvent.tab();
  await userEvent.tab(); // Play: Previous is disabled on the first sentence
  await userEvent.tab(); // Next sentence
  await userEvent.keyboard(' ');
  expectSentence(2);
  expect(screen.getByRole('button', { name: 'Play' })).toBeVisible();
});

it('keeps the same audio, its speed and its mode when the layout changes', async () => {
  const { rerender } = render(<Wrapper />);
  const before = audio();
  await userEvent.click(screen.getByRole('button', { name: '1.25x' }));
  await userEvent.click(screen.getByRole('button', { name: 'One sentence' }));
  await userEvent.click(screen.getByRole('button', { name: 'Play' }));

  rerender(<Wrapper layout="bar" />);
  await userEvent.click(screen.getByRole('button', { name: 'Show player' }));
  expect(audio()).toBe(before);
  expect(timesPlayed()).toBe(1);
  expect(screen.getByRole('button', { name: 'Pause' })).toBeVisible();
  expect(screen.getByRole('button', { name: '1.25x' })).toHaveAttribute('aria-pressed', 'true');
  expect(screen.getByRole('button', { name: 'One sentence' })).toHaveAttribute(
    'aria-pressed',
    'true',
  );
  expect(screen.queryByLabelText('Go to sentence')).not.toBeInTheDocument();
});

it('hides the bar at first, and shows and hides it with one button', async () => {
  render(<Wrapper layout="bar" />);
  expect(screen.queryByRole('slider')).not.toBeInTheDocument();
  expect(screen.queryByRole('button', { name: 'Play' })).not.toBeInTheDocument();

  const toggle = screen.getByRole('button', { name: 'Show player' });
  toggle.focus();
  await userEvent.keyboard('{Enter}');
  expect(screen.getByRole('slider', { name: 'Position' })).toBeVisible();
  expect(toggle).toHaveFocus();
  expect(toggle).toHaveAccessibleName('Hide player');

  await userEvent.keyboard('{Enter}');
  expect(screen.queryByRole('slider')).not.toBeInTheDocument();
  expect(toggle).toHaveFocus();
});

it('has no button to hide the large player', () => {
  render(<Wrapper />);
  expect(screen.queryByRole('button', { name: 'Hide player' })).not.toBeInTheDocument();
});

it('goes on playing while the bar is hidden, also to the next sentence', async () => {
  render(<Wrapper layout="bar" />);
  const before = audio();
  await userEvent.click(screen.getByRole('button', { name: 'Show player' }));
  await userEvent.click(screen.getByRole('button', { name: '1.25x' }));
  await userEvent.click(screen.getByRole('button', { name: 'Play' }));
  const pause = vi.mocked(HTMLMediaElement.prototype).pause.mock.calls.length;

  await userEvent.click(screen.getByRole('button', { name: 'Hide player' }));
  expect(audio()).toBe(before);
  expect(timesPlayed()).toBe(1);
  expect(vi.mocked(HTMLMediaElement.prototype).pause.mock.calls).toHaveLength(pause);
  fireEvent.ended(audio());
  expect(audio()).toHaveAttribute('src', '/api/audio/2.wav');
  expect(audio().playbackRate).toBe(1.25);
  expect(timesPlayed()).toBe(2);

  await userEvent.click(screen.getByRole('button', { name: 'Show player' }));
  expectSentence(2);
  expect(screen.getByRole('button', { name: 'Pause' })).toBeVisible();
});

it('works from the keyboard while the bar is hidden', async () => {
  render(<Wrapper layout="bar" />);
  await userEvent.keyboard(' ');
  expect(timesPlayed()).toBe(1);
  await userEvent.keyboard('{ArrowRight}');
  expect(audio()).toHaveAttribute('src', '/api/audio/2.wav');
  await userEvent.keyboard('{ArrowLeft}');
  expect(audio()).toHaveAttribute('src', '/api/audio/1.wav');
  await userEvent.keyboard('-');
  expect(audio().playbackRate).toBe(0.75);
  await userEvent.keyboard('++');
  expect(audio().playbackRate).toBe(1.25);

  await userEvent.keyboard(' ');
  await userEvent.click(screen.getByRole('button', { name: 'Show player' }));
  expect(screen.getByRole('button', { name: 'Play' })).toBeVisible();
});

it('goes to a typed sentence on Enter, and leaves the keys to the field', async () => {
  render(<Wrapper sentences={withAudio(12, ...Array.from({ length: 12 }, (_, i) => i + 1))} />);
  const field = screen.getByLabelText('Go to sentence');
  await userEvent.clear(field);
  await userEvent.type(field, '11');
  expectSentence(1, 12); // not yet
  await userEvent.keyboard('{Enter}');
  expectSentence(11, 12);
  expect(field).toHaveValue(11);

  await userEvent.keyboard('{ArrowLeft}');
  expectSentence(11, 12);
  await userEvent.clear(field);
  await userEvent.type(field, '99');
  await userEvent.tab();
  expectSentence(12, 12); // the last one
  await userEvent.clear(field);
  await userEvent.tab();
  expect(field).toHaveValue(12); // left empty: stays where it was
});

it('skips the sentences without audio', async () => {
  render(<Wrapper sentences={withAudio(5, 2, 4)} />);
  expect(screen.getByText('Sentences 1, 3 and 5 have no audio.')).toBeVisible();
  expect(audio()).not.toHaveAttribute('src');

  await userEvent.click(screen.getByRole('button', { name: 'Play' }));
  expectSentence(2, 5);
  fireEvent.ended(audio());
  expectSentence(4, 5);
  expect(screen.getByRole('button', { name: 'Next sentence' })).toBeDisabled();
  await userEvent.keyboard('{ArrowLeft}');
  expectSentence(2, 5);

  // While it plays, it never stops at a silent sentence.
  fireEvent.change(screen.getByRole('slider'), { target: { value: '3' } });
  expectSentence(4, 5);
  fireEvent.ended(audio());
  expect(screen.getByRole('button', { name: 'Play' })).toBeVisible();
});

it('leaves the keys to an open dialog', () => {
  render(
    <>
      <Wrapper />
      <dialog open>
        <button>Cancel</button>
      </dialog>
    </>,
  );
  fireEvent.keyDown(screen.getByRole('button', { name: 'Cancel' }), { key: ' ' });
  fireEvent.keyDown(document.body, { key: 'ArrowRight' });
  expect(timesPlayed()).toBe(0);
  expectSentence(1);
});
