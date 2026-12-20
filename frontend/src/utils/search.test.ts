import { expect, it } from 'vitest';
import { matches } from './search';

it('ignores case, width and surrounding spaces', () => {
  expect(matches(' ２０日 ', '20日から雪')).toBe(true);
  expect(matches('STATION', null, 'station')).toBe(true);
  expect(matches('駅', null, '電車')).toBe(false);
  expect(matches('', '電車')).toBe(true);
});
