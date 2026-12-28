import { act, screen } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { expect, it, vi } from 'vitest';
import type { RunState } from '../../api/types';
import {
  answer,
  makeDraft,
  makeMaking,
  makeRun,
  paused,
  pausedSpending,
  renderAt,
  stopped,
} from '../../test/helpers';
import { RunNotice } from './RunNotice';

type Unfinished = Exclude<RunState, { status: 'running' | 'ready' }>;

const show = (state: Unfinished, error: string | null = null, reason: string | null = null) => {
  const onStart = vi.fn();
  renderAt(
    <RunNotice
      run={makeRun(state, { error })}
      errorReason={reason}
      disabled={false}
      onStart={onStart}
    />,
  );
  return onStart;
};

it('lets a paused run continue once the limit has reset', () => {
  vi.useFakeTimers({ now: new Date('2026-12-19T07:59:00Z') });
  show(paused('2026-12-19T08:00:00Z'));
  expect(screen.getByRole('button', { name: 'Resume' })).toBeDisabled();
  expect(screen.getByText(/works again after the reset/)).toBeVisible();
  act(() => {
    vi.advanceTimersByTime(61_000);
  });
  expect(screen.getByRole('button', { name: 'Resume' })).toBeEnabled();
});

it('lets a run at the spending limit continue at once, and links to the limit', async () => {
  const state = pausedSpending(new Date(Date.now() + 86_400_000).toISOString());
  const onStart = show(state);
  expect(screen.getByText(/monthly spending limit was reached/)).toBeVisible();
  expect(screen.getByRole('link', { name: 'Raise the limit in Settings' })).toHaveAttribute(
    'href',
    '/settings',
  );
  expect(await screen.findByText('Spent this month: €1.25 of €5.00')).toBeVisible();
  await userEvent.click(screen.getByRole('button', { name: 'Resume' }));
  expect(onStart).toHaveBeenCalledWith({ resume_run_id: 'run1' });
});

it('resumes an interrupted run', async () => {
  const onStart = show(stopped('interrupted'));
  await userEvent.click(screen.getByRole('button', { name: 'Resume' }));
  expect(onStart).toHaveBeenCalledWith({ resume_run_id: 'run1' });
});

it('retries a failed run', async () => {
  const onStart = show(stopped('failed'), 'Gemini 503');
  expect(screen.getByText('Gemini 503')).toBeVisible();
  await userEvent.click(screen.getByRole('button', { name: 'Try again' }));
  // The server decides whether a retry would only meet the same bad article.
  expect(onStart.mock.calls).toEqual([[{}]]);
});

it('does not offer to continue a run that cannot', () => {
  show(stopped('failed', false), null, 'Nothing left to do');
  expect(screen.queryByRole('button', { name: 'Try again' })).not.toBeInTheDocument();
  expect(screen.getByText('Nothing left to do')).toBeVisible();
  expect(screen.getByText('This lesson cannot be continued.')).toBeVisible();
});

it('shows the requests left while paused, and the drafts so far', async () => {
  answer(
    '/runs/run1/making',
    makeMaking({
      run: makeRun(stopped('interrupted')),
      next_node: 'grader',
      drafts: [makeDraft({ grade: null, fidelity: null })],
    }),
  );
  show(paused(new Date(Date.now() + 3_600_000).toISOString()));
  expect(await screen.findByText('gemini-4-hydrogen: 16 of 20 requests left')).toBeVisible();
  const drafts = await screen.findByRole('list', { name: 'Drafts' });
  expect(drafts).toHaveTextContent('Facts✓ PassedLevel■ Stopped hereFidelity– Not checked');
  expect(screen.getByText('新しい電車')).toBeVisible();
});

it('says where an interrupted run stopped', async () => {
  const run = makeRun(stopped('interrupted'));
  const drafts = [makeDraft({ fidelity: null })];
  answer('/runs/run1/making', makeMaking({ run, next_node: 'fidelity', drafts }));
  show(stopped('interrupted'));
  expect(
    await screen.findByText('Making the lesson stopped at draft 1, fidelity check.'),
  ).toBeVisible();
  expect(screen.getByRole('heading', { name: 'Where it stopped' })).toBeVisible();
});
