import { expect, it } from 'vitest';
import { mustWaitForReset } from './runs';

it('waits only for the daily limit, and only until it resets', () => {
  expect(mustWaitForReset('paused_quota', false)).toBe(true);
  expect(mustWaitForReset('paused_quota', true)).toBe(false);
  expect(mustWaitForReset('paused_spending', false)).toBe(false);
  expect(mustWaitForReset('failed', true)).toBe(false);
});
