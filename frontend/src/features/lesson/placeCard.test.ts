import { expect, it } from 'vitest';
import { placeCard } from './placeCard';

const panel = { left: 0, top: 200, right: 1400, bottom: 900 };
const word = (left: number, top: number) => ({ left, top, right: left + 50, bottom: top + 30 });

it('puts the card under the word, from its start', () => {
  expect(placeCard(word(100, 300), panel)).toEqual({ above: false, alignRight: false });
});

it('keeps the card inside the panel near the right edge and near the player bar', () => {
  expect(placeCard(word(1200, 300), panel)).toEqual({ above: false, alignRight: true });
  expect(placeCard(word(100, 800), panel)).toEqual({ above: true, alignRight: false });
});

it('takes the side with more room when the card fits on neither', () => {
  const low = { ...panel, bottom: 500 };
  expect(placeCard(word(100, 220), low).above).toBe(false);
  expect(placeCard(word(100, 440), low).above).toBe(true);
});
