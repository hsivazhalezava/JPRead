import { act, renderHook } from '@testing-library/react';
import { afterEach, beforeEach, expect, it, vi } from 'vitest';
import { useHasPassed } from './useHasPassed';

const DAY_MS = 24 * 60 * 60 * 1000;
const LONGEST_MS = 2 ** 31 - 1; // of one timer
const wait = (ms: number) => act(() => vi.advanceTimersByTimeAsync(ms));

beforeEach(() => void vi.useFakeTimers({ now: new Date('2026-12-01T09:00:00Z') }));
afterEach(() => void vi.useRealTimers());

it('changes when the moment passes', async () => {
  const { result } = renderHook(() => useHasPassed('2026-12-01T10:00:00Z'));
  await wait(DAY_MS / 24 - 1);
  expect(result.current).toBe(false);
  await wait(1);
  expect(result.current).toBe(true);
});

it('waits for a moment a month away, which is longer than one timer can be', async () => {
  const timers = vi.spyOn(window, 'setTimeout');
  const { result } = renderHook(() => useHasPassed('2027-01-01T09:00:00Z'));
  await wait(LONGEST_MS); // the next timer starts here
  await wait(31 * DAY_MS - LONGEST_MS - 1);
  expect(result.current).toBe(false);
  await wait(1);
  expect(result.current).toBe(true);
  expect(timers.mock.calls.every(([, ms]) => Number(ms) <= LONGEST_MS)).toBe(true);
});

it('has passed if there is no moment', () => {
  expect(renderHook(() => useHasPassed(null)).result.current).toBe(true);
});
