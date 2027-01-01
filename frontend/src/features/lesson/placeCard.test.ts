import { expect, it } from 'vitest';
import { placeCard } from './placeCard';

const card = { width: 300, height: 300 };
const panel = { left: 0, top: 200, right: 1400, bottom: 900 };
const word = (left: number, top: number) => ({ left, top, right: left + 50, bottom: top + 30 });

it('puts the card under the word, from its start', () => {
  expect(placeCard(word(100, 300), panel, card)).toEqual({ above: false, alignRight: false });
});

it('keeps the card inside the panel near the right edge and near the player bar', () => {
  expect(placeCard(word(1200, 300), panel, card)).toEqual({ above: false, alignRight: true });
  expect(placeCard(word(100, 800), panel, card)).toEqual({ above: true, alignRight: false });
});

it('goes to the left from a word in the right half', () => {
  expect(placeCard(word(660, 300), panel, card).alignRight).toBe(false);
  expect(placeCard(word(690, 300), panel, card).alignRight).toBe(true);
});

it('takes the side with more room when the card fits on neither', () => {
  const low = { ...panel, bottom: 500 };
  expect(placeCard(word(100, 220), low, card).above).toBe(false);
  expect(placeCard(word(100, 440), low, card).above).toBe(true);
});

it('goes over the word if there is room up to the top of the window, past the panel', () => {
  const low = { ...panel, bottom: 560 };
  expect(placeCard(word(100, 320), low, card).above).toBe(true); // 210 below, 120 in the panel
});
