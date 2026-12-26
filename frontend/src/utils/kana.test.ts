import { expect, it } from 'vitest';
import { sameReading } from './kana';

it('takes katakana and hiragana readings as the same', () => {
  expect(sameReading('ヘリコプター', 'へりこぷたー')).toBe(true);
  expect(sameReading('ヴァイオリン', 'ゔぁいおりん')).toBe(true);
  expect(sameReading('たね', 'しゅ')).toBe(false);
});
