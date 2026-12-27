import { screen } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { expect, it } from 'vitest';
import { App } from '../../App';
import { accept, answer, makeRun, makeStatus, renderAt, RUNNING } from '../../test/helpers';

const fillIn = async () => {
  answer('/lessons', []);
  answer('/runs/unfinished', []);
  renderAt(<App />, '/library');
  await screen.findByRole('heading', { name: 'No lessons yet' });
  const [paste] = screen.getAllByRole('button', { name: 'Paste text' });
  if (!paste) throw new Error('no button');
  await userEvent.click(paste);
  expect(screen.getByRole('button', { name: 'Make lesson' })).toBeDisabled();
  await userEvent.type(screen.getByLabelText('Title'), '日記');
  await userEvent.type(screen.getByLabelText('Japanese text'), '駅に行った。');
};

it('stores the text and starts its lesson', async () => {
  await fillIn();
  expect(screen.getByText('6 characters, about 1 sentence')).toBeVisible();
  expect(screen.getByText(/Gemini's free tier/)).toBeVisible();
  const pasted = accept('post', '/paste', { article_id: 'paste:1' }, 201);
  const started = accept('post', '/runs', { id: 'run1', resumed: false }, 202);
  const run = makeRun(RUNNING, { source: 'paste' });
  answer('/lessons/today', { date: '2026-12-19', lesson: null, run });
  answer('/status', makeStatus());
  await userEvent.click(screen.getByRole('button', { name: 'Make lesson' }));
  expect(await screen.findByRole('heading', { name: 'Making the lesson' })).toBeVisible();
  expect(pasted).toEqual([{ title: '日記', text: '駅に行った。' }]);
  expect(started).toEqual([{ source: 'paste', new_run: true }]);
});

it('guesses the sentences from their endings', async () => {
  await fillIn();
  await userEvent.type(screen.getByLabelText('Japanese text'), '雨だった！\n帰る？');
  expect(screen.getByText('14 characters, about 3 sentences')).toBeVisible();
});

it('does not store the text twice when only the lesson could not start', async () => {
  await fillIn();
  const pasted = accept('post', '/paste', { article_id: 'paste:1' }, 201);
  const started = accept('post', '/runs', { detail: 'Another run is in progress.' }, 409);
  const make = screen.getByRole('button', { name: 'Make lesson' });
  await userEvent.click(make);
  expect(await screen.findByRole('alert')).toHaveTextContent('Another run is in progress.');
  expect(screen.getByText(/The text is stored/)).toBeVisible();
  await userEvent.click(make);
  await expect.poll(() => started.length).toBe(2);
  expect(pasted).toHaveLength(1);
});

it('keeps the text when it is refused', async () => {
  await fillIn();
  accept('post', '/paste', { detail: 'The text has no Japanese in it.' }, 422);
  await userEvent.click(screen.getByRole('button', { name: 'Make lesson' }));
  expect(await screen.findByRole('alert')).toHaveTextContent('no Japanese');
  expect(screen.queryByText(/The text is stored/)).not.toBeInTheDocument();
  expect(screen.getByLabelText('Japanese text')).toBeEnabled();
});

it('needs no title', async () => {
  await fillIn();
  const pasted = accept('post', '/paste', { detail: 'Busy.' }, 409);
  await userEvent.clear(screen.getByLabelText('Title'));
  await userEvent.click(screen.getByRole('button', { name: 'Make lesson' }));
  await expect.poll(() => pasted).toEqual([{ title: '無題', text: '駅に行った。' }]);
});
