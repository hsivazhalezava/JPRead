import { http, HttpResponse } from 'msw';
import { expect, it } from 'vitest';
import { accept, server } from '../test/helpers';
import { get, post } from './client';

it('sends JSON and returns the answer', async () => {
  const received = accept('post', '/runs', { id: 'r' });
  await expect(post('/runs', { new_run: true })).resolves.toEqual({ id: 'r' });
  expect(received).toEqual([{ new_run: true }]);
});

it('reports the reason the server gives', async () => {
  server.use(
    http.get('*/api/status', () =>
      HttpResponse.json({ detail: 'A run is in progress.' }, { status: 409 }),
    ),
  );
  await expect(get('/status')).rejects.toMatchObject({
    message: 'A run is in progress.',
    status: 409,
  });
});

it('says so when the server is down or answers without JSON', async () => {
  server.use(http.get('*/api/status', () => HttpResponse.error()));
  await expect(get('/status')).rejects.toThrow('The server does not answer');
  server.use(http.get('*/api/status', () => new HttpResponse('<html>', { status: 502 })));
  await expect(get('/status')).rejects.toThrow('error 502');
});
