import { screen } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { http, HttpResponse } from 'msw';
import { expect, it } from 'vitest';
import { App } from '../../App';
import {
  accept,
  answer,
  makeLesson,
  makeRemakeOptions,
  makeRun,
  makeStatus,
  renderAt,
  RUNNING,
  server,
} from '../../test/helpers';

it('opens a lesson from its address', async () => {
  answer('/lessons/run1', makeLesson());
  renderAt(<App />, '/lessons/run1');
  expect(await screen.findByRole('heading', { name: '新しい電車' })).toBeVisible();
});

it('says when there is no such lesson', async () => {
  server.use(
    http.get('*/api/lessons/x', () =>
      HttpResponse.json({ detail: 'No lesson x.' }, { status: 404 }),
    ),
  );
  renderAt(<App />, '/lessons/x');
  expect(await screen.findByRole('alert')).toHaveTextContent('No lesson x.');
});

it('shows the progress of a remake on Today', async () => {
  answer('/lessons/run1', makeLesson());
  answer('/lessons/run1/remake', makeRemakeOptions());
  accept('post', '/runs', { id: 'run2', resumed: false }, 202);
  const run = makeRun(RUNNING, { id: 'run2', is_remake: true, remade_from_id: 'run1' });
  answer('/lessons/today', { date: '2026-12-29', lesson: null, run });
  answer('/status', makeStatus());
  renderAt(<App />, '/lessons/run1');
  await userEvent.click(await screen.findByRole('button', { name: 'Show lesson details' }));
  await userEvent.click(screen.getByRole('button', { name: 'Remake lesson' }));
  await userEvent.click(await screen.findByRole('button', { name: 'Remake at N3' }));
  expect(await screen.findByRole('heading', { name: 'Remaking the lesson' })).toBeVisible();
});
