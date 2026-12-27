import { render, screen, waitFor } from '@testing-library/react';
import { expect, it, vi } from 'vitest';
import {
  answer,
  FakeEventSource,
  makeDraft,
  makeGrade,
  makeMaking,
  makeRun,
  node,
  progress,
  READY,
  RUNNING,
} from '../../test/helpers';
import { RunProgress } from './RunProgress';

const start = () => {
  const onEnd = vi.fn();
  const { unmount } = render(<RunProgress run={makeRun(RUNNING)} onEnd={onEnd} />);
  const source = FakeEventSource.instances.at(-1);
  if (!source) throw new Error('no EventSource');
  return { onEnd, source, unmount };
};

const activeStep = () => screen.getByRole('listitem', { current: 'step' });

it('says what is being done, and marks the active step', () => {
  const { source } = start();
  expect(source.url).toBe('/api/runs/run1/events');
  source.send(node('split', 'started'));
  source.send(progress('split', 'split: 1 part'));
  expect(activeStep()).toHaveTextContent('SplitWorking...');
  source.send(node('split', 'done'));
  expect(screen.getByRole('status')).toHaveTextContent('Draft 1: simplifying');
  expect(screen.getByText('split: 1 part')).not.toBeVisible(); // under All messages
  expect(activeStep()).toHaveTextContent('SimplifyWorking...');
});

it('ends when the stream ends, not already at the final status', () => {
  const { onEnd, source } = start();
  source.drop(FakeEventSource.CONNECTING); // a lost connection; the browser reconnects
  expect(onEnd).not.toHaveBeenCalled();
  source.send({ seq: 1, type: 'status', status: 'failed', error: 'Outage', resets_at: null });
  expect(onEnd).not.toHaveBeenCalled();
  source.drop(FakeEventSource.CONNECTING);
  expect(onEnd).toHaveBeenCalledExactlyOnceWith('Outage');
  expect(source.readyState).toBe(FakeEventSource.CLOSED);
});

it('polls a run that has no stream, such as one from the CLI', async () => {
  answer('/runs/run1', makeRun(READY));
  const { onEnd, source } = start();
  source.send({ seq: 0, type: 'status', status: 'running', error: null, resets_at: null });
  source.drop(FakeEventSource.CLOSED); // 204
  await waitFor(() => expect(onEnd).toHaveBeenCalledExactlyOnceWith(null));
});

it('closes the stream when the page is left', () => {
  const { source, unmount } = start();
  unmount();
  expect(source.readyState).toBe(FakeEventSource.CLOSED);
});

it('shows each draft with its checks, and fetches them again as steps start', async () => {
  const failed = makeDraft({ grade: makeGrade({ passed: false, problems: ['Too hard: 施行'] }) });
  let drafts = [failed];
  answer('/runs/run1/making', () => makeMaking({ drafts }));
  const { source } = start();
  expect(await screen.findByText('Too hard: 施行')).toBeVisible();

  drafts = [failed, makeDraft({ index: 2, facts: null, grade: null, fidelity: null })];
  source.send(node('guardrail', 'started'));
  const second = (await screen.findByText('Draft 2')).closest('li');
  expect(second).toHaveTextContent('Facts… CheckingLevelWaitingFidelityWaiting');
});
