import { instance } from '../../test/helpers';
import { fireEvent, render, screen } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { expect, it, vi } from 'vitest';
import { BookPlayer } from './BookPlayer';
import type { PlayerLayout } from './PlayerFrame';

const audio = () => instance(screen.getByTestId('audio'), HTMLAudioElement);

const show = (duration = 291, layout: PlayerLayout = 'large') => {
  render(<BookPlayer url="/book.mp3" layout={layout} />);
  Object.defineProperty(audio(), 'duration', { value: duration });
  fireEvent.loadedMetadata(audio());
};

const position = () => screen.getByRole('slider', { name: 'Position' });

const playTo = (seconds: number) => {
  audio().currentTime = seconds;
  fireEvent.timeUpdate(audio());
};

it('says when the narration cannot be loaded, and loads it again on request', async () => {
  vi.mocked(HTMLMediaElement.prototype).play.mockRejectedValue(
    new DOMException('no source', 'NotSupportedError'),
  );
  show();
  fireEvent.error(audio());
  expect(screen.getByRole('alert')).toHaveTextContent('could not be loaded');
  await userEvent.click(screen.getByRole('button', { name: 'Play' }));
  expect(await screen.findByRole('button', { name: 'Play' })).toBeVisible(); // not stuck on Pause

  await userEvent.click(screen.getByRole('button', { name: 'Try again' }));
  expect(vi.mocked(HTMLMediaElement.prototype).load.mock.calls).toHaveLength(1);
  expect(screen.queryByRole('alert')).not.toBeInTheDocument();
});

it('shows the hidden bar when the narration cannot be loaded', () => {
  show(291, 'bar');
  expect(screen.queryByRole('slider')).not.toBeInTheDocument();
  fireEvent.error(audio());
  expect(screen.getByRole('alert')).toHaveTextContent('could not be loaded');
  expect(position()).toBeVisible();
});

it('shows the position and moves with the slider and the buttons', async () => {
  show();
  expect(position()).toHaveAttribute('aria-valuetext', '0:00 of 4:51');
  expect(screen.getByRole('button', { name: 'Back 10 seconds' })).toBeDisabled();

  playTo(65.4);
  expect(position()).toHaveAttribute('aria-valuetext', '1:05 of 4:51');
  await userEvent.click(screen.getByRole('button', { name: 'Forward 10 seconds' }));
  expect(audio().currentTime).toBeCloseTo(75.4);

  fireEvent.change(position(), { target: { value: '285' } });
  expect(audio().currentTime).toBe(285);
  await userEvent.click(screen.getByRole('button', { name: 'Forward 10 seconds' }));
  expect(audio().currentTime).toBe(291); // not past the end
  expect(screen.getByRole('button', { name: 'Forward 10 seconds' })).toBeDisabled();
});

it('goes back to the start when the narration ends', async () => {
  show();
  await userEvent.click(screen.getByRole('button', { name: 'Play' }));
  expect(screen.getByRole('button', { name: 'Pause' })).toBeVisible();
  playTo(291);
  fireEvent.ended(audio());
  expect(screen.getByRole('button', { name: 'Play' })).toBeVisible();
  expect(position()).toHaveAttribute('aria-valuetext', '0:00 of 4:51');
});

it('works from the keyboard', async () => {
  show();
  await userEvent.keyboard(' ');
  expect(screen.getByRole('button', { name: 'Pause' })).toBeVisible();
  playTo(25);
  await userEvent.keyboard('{ArrowLeft}');
  expect(audio().currentTime).toBe(15);
  await userEvent.keyboard('{ArrowRight}');
  expect(audio().currentTime).toBe(25);
  await userEvent.keyboard('-');
  expect(audio().playbackRate).toBe(0.75);
  expect(audio().preservesPitch).toBe(true);
});
