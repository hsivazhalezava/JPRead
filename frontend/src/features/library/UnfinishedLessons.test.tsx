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
  renderAt,
  RUNNING,
  stopped,
} from '../../test/helpers';

const show = async (lessons: UnfinishedLesson[]) => {
  answer('/lessons', []);
  answer('/runs/unfinished', lessons);
  renderAt(<App />, '/library');
  await screen.findByText(/No lessons yet/);
};

const item = (text: string) => {
  const found = screen.getAllByRole('listitem').find((li) => li.textContent.includes(text));
  if (!found) throw new Error(`no item with ${text}`);
  return within(found);
};

it('is collapsed, and resumes a lesson on the Today screen', async () => {
  await show([{ run: makeRun(stopped('interrupted')), title: '新しい電車', can_continue: true }]);
  const summary = await screen.findByText('Unfinished lessons (1)');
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
      run: makeRun(paused('2999-01-01T08:00:00Z'), { id: 'a' }),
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
  await userEvent.click(await screen.findByText('Unfinished lessons (5)'));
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
  await userEvent.click(await screen.findByText('Unfinished lessons (1)'));
  const book = screen.getByText('眠い町').closest('li');
  expect(book).toHaveTextContent('Tadoku. Failed');
  expect(book).not.toHaveTextContent('N3');
});

it('says why a lesson could not be resumed', async () => {
  await show([{ run: makeRun(stopped('interrupted')), title: '新しい電車', can_continue: true }]);
  await userEvent.click(await screen.findByText('Unfinished lessons (1)'));
  accept('post', '/runs', { detail: 'Another lesson run is in progress.' }, 409);
  await userEvent.click(screen.getByRole('button', { name: 'Resume' }));
  expect(await screen.findByRole('alert')).toHaveTextContent('Another lesson run is in progress.');
});

it('shows nothing when every lesson is finished', async () => {
  await show([]);
  expect(screen.queryByText(/Unfinished/)).not.toBeInTheDocument();
});
