import { act, renderHook, waitFor } from '@testing-library/react';
import { http, HttpResponse } from 'msw';
import { expect, it } from 'vitest';
import { answer, server } from '../test/helpers';
import { useGet } from './useGet';

it('loads, reloads and does not show the data of an older path', async () => {
  let n = 0;
  answer('/a', () => ({ n: ++n }));
  answer('/b', { n: 100 });
  const { result, rerender } = renderHook(({ path }) => useGet<{ n: number }>(path), {
    initialProps: { path: '/a' },
  });
  expect(result.current.isFirstLoad).toBe(true);
  await waitFor(() => expect(result.current.data).toEqual({ n: 1 }));

  act(() => result.current.reload());
  expect(result.current.data).toEqual({ n: 1 });
  await waitFor(() => expect(result.current.data).toEqual({ n: 2 }));

  rerender({ path: '/b' });
  expect(result.current.data).toBeNull();
  await waitFor(() => expect(result.current.data).toEqual({ n: 100 }));
});

it('keeps the data beside the error when a reload fails, but not for another path', async () => {
  answer('/a', { n: 1 });
  const { result, rerender } = renderHook(({ path }) => useGet<{ n: number }>(path), {
    initialProps: { path: '/a' },
  });
  await waitFor(() => expect(result.current.data).toEqual({ n: 1 }));

  server.use(http.get('*/api/*', () => HttpResponse.json({ detail: 'No.' }, { status: 500 })));
  act(() => result.current.reload());
  await waitFor(() => expect(result.current.error).toBe('No.'));
  expect(result.current.data).toEqual({ n: 1 });

  rerender({ path: '/b' });
  await waitFor(() => expect(result.current.error).toBe('No.'));
  expect(result.current.data).toBeNull();
});

it('reports an error', async () => {
  server.use(http.get('*/api/a', () => HttpResponse.json({ detail: 'No.' }, { status: 404 })));
  const { result } = renderHook(() => useGet('/a'));
  await waitFor(() => expect(result.current.error).toBe('No.'));
});

it('fetches nothing while the path is null', async () => {
  answer('/a', { n: 1 });
  const initialProps: { path: string | null } = { path: null };
  const { result, rerender } = renderHook(({ path }) => useGet(path), { initialProps });
  expect(result.current).toMatchObject({ data: null, isFirstLoad: false });

  rerender({ path: '/a' });
  await waitFor(() => expect(result.current.data).toEqual({ n: 1 }));
  rerender({ path: null });
  expect(result.current).toMatchObject({ data: null, isFirstLoad: false });
});
