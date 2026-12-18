import { act, renderHook } from '@testing-library/react';
import { expect, it } from 'vitest';
import { useAction } from './useAction';

it('keeps the error until the next try', async () => {
  const { result } = renderHook(() => useAction());
  await act(() => result.current.run(() => Promise.reject(new Error('Failed.'))));
  expect(result.current).toMatchObject({ busy: false, error: 'Failed.' });
  await act(() => result.current.run(() => Promise.resolve()));
  expect(result.current.error).toBeNull();
});
