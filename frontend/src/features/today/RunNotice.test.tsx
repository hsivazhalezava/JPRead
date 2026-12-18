import { act, screen } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { expect, it, vi } from 'vitest';
import type { RunState } from '../../api/types';
import { makeRun, paused, renderAt, stopped } from '../../test/helpers';
import { RunNotice } from './RunNotice';

type Unfinished = Exclude<RunState, { status: 'running' | 'ready' }>;

const show = (state: Unfinished, error: string | null = null, reason: string | null = null) => {
  const onStart = vi.fn();
  renderAt(
    <RunNotice
      run={makeRun(state, { error })}
      reason={reason}
      disabled={false}
      newDisabled={false}
      onStart={onStart}
    />,
  );
  return onStart;
};

it('lets a paused run continue once the limit has reset', () => {
  vi.useFakeTimers({ now: new Date('2026-12-19T07:59:00Z') });
  show(paused('2026-12-19T08:00:00Z'));
  expect(screen.getByRole('button', { name: 'Resume' })).toBeDisabled();
  act(() => {
    vi.advanceTimersByTime(61_000);
  });
  expect(screen.getByRole('button', { name: 'Resume' })).toBeEnabled();
});

it('resumes an interrupted run', async () => {
  const onStart = show(stopped('interrupted'));
  await userEvent.click(screen.getByRole('button', { name: 'Resume' }));
  expect(onStart).toHaveBeenCalledWith({ resume_run_id: 'run1' });
});

it('retries a failed run, or starts a new one', async () => {
  const onStart = show(stopped('failed'), 'Gemini 503');
  expect(screen.getByText('Gemini 503')).toBeVisible();
  await userEvent.click(screen.getByRole('button', { name: 'Try again' }));
  await userEvent.click(screen.getByRole('button', { name: 'Make a new lesson' }));
  // The server decides whether a retry would only meet the same bad article.
  expect(onStart.mock.calls).toEqual([[{}], [{ new_run: true }]]);
});

it('only offers a new lesson when the run cannot continue', () => {
  show(stopped('failed', false), null, 'Nothing left to do');
  expect(screen.queryByRole('button', { name: 'Try again' })).not.toBeInTheDocument();
  expect(screen.getByText('Nothing left to do')).toBeVisible();
  expect(screen.getByRole('button', { name: 'Make a new lesson' })).toBeEnabled();
});
