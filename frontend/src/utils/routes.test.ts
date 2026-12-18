import { expect, it } from 'vitest';
import { lessonRoute, makingRoute } from './routes';

it('fills in the id', () => {
  expect(lessonRoute('run1')).toBe('/lessons/run1');
  expect(makingRoute('run1')).toBe('/runs/run1');
});
