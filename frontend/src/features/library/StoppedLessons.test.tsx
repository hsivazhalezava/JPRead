import { screen, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { expect, it } from 'vitest';
import { App } from '../../App';
import type { UnfinishedLesson } from '../../api/types';
import {
  accept,
  answer,
  makeRun,
  makeStatus,
  paused,
  pausedSpending,
  renderAt,
  RUNNING,
  stopped,
} from '../../test/helpers';

const IN_HOURS = new Date(Date.now() + 3 * 3_600_000).toISOString();

const show = async (lessons: UnfinishedLesson[]) => {
  answer('/lessons', []);
  answer('/runs/unfinished', lessons);
  renderAt(<App />, '/library');
  await screen.findByText(/No lessons yet/);
};

const item = (text: string) => {
  const found = screen.getAllByRole('row').find((row) => row.textContent.includes(text));
  if (!found) throw new Error(`no row with ${text}`);
  return within(found);
};

it('is collapsed, and resumes a lesson on the Today screen', async () => {
  await show([{ run: makeRun(stopped('interrupted')), title: '新しい電車', can_continue: true }]);
  const summary = await screen.findByRole('heading', { name: 'Stopped while being made 1' });
  expect(screen.getByText('新しい電車')).not.toBeVisible();
  await userEvent.click(summary);
  expect(screen.getByText('新しい電車')).toBeVisible();

  const started = accept('post', '/runs', { id: 'run1', resumed: true }, 202);
  answer('/lessons/today', { date: '2026-12-19', lesson: null, run: makeRun(RUNNING) });
  answer('/status', makeStatus());
  await userEvent.click(screen.getByRole('button', { name: 'Resume' }));
  expect(await screen.findByRole('heading', { name: 'Making the lesson' })).toBeVisible();
  expect(started).toEqual([{ resume_run_id: 'run1' }]);
});

it('offers to continue only the lessons that can', async () => {
  await show([
    {
      run: makeRun(paused(IN_HOURS), { id: 'a' }),
      title: '待つ',
      can_continue: true,
    },
    {
      run: makeRun(paused('2020-01-01T08:00:00Z'), { id: 'b' }),
      title: '続く',
      can_continue: true,
    },
    { run: makeRun(stopped('interrupted', false), { id: 'c' }), title: '別', can_continue: false },
    {
      run: makeRun(stopped('failed'), { id: 'd', error: 'Bad output' }),
      title: null,
      can_continue: false,
    },
    {
      run: makeRun(stopped('failed'), { id: 'e', error: 'Gemini 503' }),
      title: '混雑',
      can_continue: true,
    },
  ]);
  await userEvent.click(await screen.findByRole('heading', { name: 'Stopped while being made 5' }));
  expect(item('待つ').getByRole('button', { name: 'Resume' })).toBeDisabled();
  expect(item('続く').getByRole('button', { name: 'Resume' })).toBeEnabled();
  expect(item('別').queryByRole('button')).not.toBeInTheDocument();

  const failed = item('Bad output');
  expect(failed.queryByRole('button')).not.toBeInTheDocument();
  expect(failed.getByRole('link')).toHaveAttribute('href', '/runs/d');

  const started = accept('post', '/runs', { detail: 'Busy.' }, 409);
  await userEvent.click(item('混雑').getByRole('button', { name: 'Try again' }));
  expect(await screen.findByRole('alert')).toHaveTextContent('Busy.');
  expect(started).toEqual([{ resume_run_id: 'e' }]);
});

it('names the source of a book, which has no target level', async () => {
  const run = makeRun(stopped('failed'), { source: 'tadoku', error: 'tadoku.org answered 503' });
  await show([{ run, title: '眠い町', can_continue: true }]);
  await userEvent.click(await screen.findByRole('heading', { name: 'Stopped while being made 1' }));
  const book = screen.getByText('眠い町').closest('tr');
  expect(book).toHaveTextContent(/Tadoku-Failed/);
  expect(book).not.toHaveTextContent('N3');
});

it('says why a lesson could not be resumed', async () => {
  await show([{ run: makeRun(stopped('interrupted')), title: '新しい電車', can_continue: true }]);
  await userEvent.click(await screen.findByRole('heading', { name: 'Stopped while being made 1' }));
  accept('post', '/runs', { detail: 'Another lesson run is in progress.' }, 409);
  await userEvent.click(screen.getByRole('button', { name: 'Resume' }));
  expect(await screen.findByRole('alert')).toHaveTextContent('Another lesson run is in progress.');
});

it('says why each lesson stopped', async () => {
  await show([
    { run: makeRun(paused(IN_HOURS), { id: 'a' }), title: '待つ', can_continue: true },
    {
      run: makeRun(paused('2020-01-01T08:00:00Z'), { id: 'b' }),
      title: '続く',
      can_continue: true,
    },
    { run: makeRun(stopped('interrupted'), { id: 'c' }), title: '切る', can_continue: true },
    { run: makeRun(stopped('interrupted', false), { id: 'd' }), title: '別', can_continue: false },
  ]);
  await userEvent.click(await screen.findByRole('heading', { name: 'Stopped while being made 4' }));
  expect(item('待つ').getByRole('cell', { name: /It resets at/ })).toBeVisible();
  expect(item('続く').getByRole('cell', { name: /It has reset since/ })).toBeVisible();
  expect(item('切る').getByRole('cell', { name: /The app stopped/ })).toBeVisible();
  expect(item('別').getByRole('cell', { name: /other AI models/ })).toBeVisible();
});

it('lets a lesson continue before the month ends, as the limit may be higher now', async () => {
  const run = makeRun(pausedSpending(IN_HOURS));
  await show([{ run, title: '新しい電車', can_continue: true }]);
  await userEvent.click(await screen.findByRole('heading', { name: 'Stopped while being made 1' }));
  expect(screen.getByRole('cell', { name: /Raise it in Settings/ })).toBeVisible();
  expect(screen.getByRole('button', { name: 'Resume' })).toBeEnabled();
});

it('shows five lessons to a page', async () => {
  const lessons = Array.from({ length: 6 }, (_, i) => ({
    run: makeRun(stopped('interrupted'), { id: `run${i}` }),
    title: `stopped ${i}`,
    can_continue: true,
  }));
  await show(lessons);
  await userEvent.click(await screen.findByRole('heading', { name: 'Stopped while being made 6' }));
  expect(screen.queryByText('stopped 5')).not.toBeInTheDocument();
  await userEvent.click(screen.getByRole('button', { name: 'Next' }));
  expect(screen.getByText('stopped 5')).toBeVisible();
});

it('shows nothing when every lesson is finished', async () => {
  await show([]);
  expect(screen.queryByText(/Stopped while/)).not.toBeInTheDocument();
});
