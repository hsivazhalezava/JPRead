import { screen } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { http, HttpResponse } from 'msw';
import { expect, it } from 'vitest';
import type { AppStatus, Today } from '../../api/types';
import {
  accept,
  answer,
  FakeEventSource,
  makeLesson,
  makeRun,
  makeStatus,
  READY,
  renderAt,
  RUNNING,
  server,
  stopped,
} from '../../test/helpers';
import { TodayPage } from './TodayPage';

const DATE = '2026-12-18';

const show = (today: () => Today, status: AppStatus = makeStatus(), url = '/') => {
  answer('/lessons/today', today);
  answer('/status', status);
  renderAt(<TodayPage />, url);
};

it('makes the first lesson of the day and opens it', async () => {
  let today: Today = { date: DATE, lesson: null, run: null };
  const started = accept('post', '/runs', { id: 'run1', resumed: false }, 202);
  show(() => today);

  const button = await screen.findByRole('button', { name: "Make today's lesson" });
  // Only the run itself says that it is running: the page must not wait for the next reload.
  answer('/runs/run1', makeRun(RUNNING));
  await expect.poll(() => button.hasAttribute('disabled')).toBe(false);
  await userEvent.click(button);
  expect(await screen.findByRole('heading', { name: 'Making the lesson' })).toBeVisible();
  expect(started).toEqual([{}]);

  today = { date: DATE, lesson: makeLesson(), run: makeRun(READY) };
  const source = FakeEventSource.instances.at(-1);
  source?.send({ seq: 1, type: 'status', status: 'ready', error: null, resets_at: null });
  source?.drop(FakeEventSource.CONNECTING);
  expect(await screen.findByRole('heading', { name: '新しい電車' })).toBeVisible();
  expect(screen.getByRole('button', { name: 'Make another lesson' })).toBeVisible();
});

it('shows the new lesson only, from its first step, when another one is made', async () => {
  let today: Today = { date: DATE, lesson: makeLesson(), run: makeRun(READY) };
  accept('post', '/runs', { id: 'run2', resumed: false }, 202);
  answer('/runs/run2', makeRun(RUNNING, { id: 'run2' }));
  show(() => today, makeStatus(), '/?step=translate');

  const button = await screen.findByRole('button', { name: 'Make another lesson' });
  await expect.poll(() => button.hasAttribute('disabled')).toBe(false);
  await userEvent.click(button);
  expect(await screen.findByRole('heading', { name: 'Making the lesson' })).toBeVisible();
  expect(screen.queryByRole('article')).not.toBeInTheDocument();
  expect(screen.getByRole('link', { name: '新しい電車' })).toHaveAttribute('href', '/lessons/run1');

  today = {
    date: DATE,
    lesson: makeLesson({ id: 'run2', title: '古い駅' }),
    run: makeRun(READY, { id: 'run2' }),
  };
  const source = FakeEventSource.instances.at(-1);
  source?.send({ seq: 1, type: 'status', status: 'ready', error: null, resets_at: null });
  source?.drop(FakeEventSource.CONNECTING);
  expect(await screen.findByRole('heading', { name: '古い駅' })).toBeVisible();
  expect(screen.queryByText('新しい電車')).not.toBeInTheDocument();
  expect(screen.getByRole('region', { name: 'Listen' })).toBeVisible();
});

it('links to the earlier lesson when a later run failed', async () => {
  const run = makeRun(stopped('failed'), { id: 'run2', error: 'Gemini 503' });
  show(() => ({ date: DATE, lesson: makeLesson(), run }));
  expect(await screen.findByText('Gemini 503')).toBeVisible();
  expect(screen.queryByRole('article')).not.toBeInTheDocument();
  expect(screen.getByRole('link', { name: '新しい電車' })).toHaveAttribute('href', '/lessons/run1');
});

it('does not start a lesson while something is missing', async () => {
  const status = makeStatus({ llm_ready: false, llm_error: 'GEMINI_API_KEY is not set.' });
  show(() => ({ date: DATE, lesson: null, run: null }), status);
  expect(await screen.findByText(/GEMINI_API_KEY/)).toBeVisible();
  expect(screen.getByRole('button', { name: "Make today's lesson" })).toBeDisabled();
});

it('shows why a lesson could not be started', async () => {
  accept('post', '/runs', { detail: 'A run is in progress.' }, 409);
  show(() => ({ date: DATE, lesson: null, run: null }));
  const button = await screen.findByRole('button', { name: "Make today's lesson" });
  await expect.poll(() => button.hasAttribute('disabled')).toBe(false);
  await userEvent.click(button);
  expect(await screen.findByRole('alert')).toHaveTextContent('A run is in progress.');
});

it('keeps what is on screen when a reload fails, and offers to try again', async () => {
  show(() => ({ date: DATE, lesson: makeLesson(), run: makeRun(RUNNING, { id: 'run2' }) }));
  expect(await screen.findByRole('link', { name: '新しい電車' })).toBeVisible();

  server.use(http.get('*/api/lessons/today', () => HttpResponse.error()));
  const source = FakeEventSource.instances.at(-1);
  source?.send({ seq: 1, type: 'status', status: 'ready', error: null, resets_at: null });
  source?.drop(FakeEventSource.CONNECTING);
  expect(await screen.findByText(/The server does not answer/)).toBeVisible();
  expect(screen.getByRole('link', { name: '新しい電車' })).toBeVisible();

  const lesson = makeLesson({ id: 'run2', title: '古い駅' });
  answer('/lessons/today', { date: DATE, lesson, run: makeRun(READY, { id: 'run2' }) });
  await userEvent.click(screen.getByRole('button', { name: 'Try again' }));
  expect(await screen.findByRole('heading', { name: '古い駅' })).toBeVisible();
  expect(screen.queryByRole('alert')).not.toBeInTheDocument();
});
