import { screen } from '@testing-library/react';
import { http, HttpResponse } from 'msw';
import { expect, it } from 'vitest';
import { App } from '../../App';
import { answer, makeLesson, renderAt, server } from '../../test/helpers';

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
