import { expect, it } from 'vitest';
import { makeSummary } from '../../test/helpers';
import { textAfterDeletion } from './textAfterDeletion';

const LONG = { parts_total: 2 };

it.each([
  { changes: {}, offerAgain: false, says: 'It will not come up again.' },
  { changes: {}, offerAgain: true, says: 'It can become a new lesson.' },
  {
    changes: LONG,
    offerAgain: false,
    says: 'It will not come up again. Its other parts will not be made.',
  },
  { changes: LONG, offerAgain: true, says: 'It can become a new lesson, from its first part.' },
  {
    changes: { source: 'paste' as const },
    offerAgain: false,
    says: 'The text you pasted is erased too.',
  },
])('says "$says"', ({ changes, offerAgain, says }) => {
  const lesson = makeSummary(changes);
  expect(textAfterDeletion(lesson, [lesson], offerAgain)).toBe(says);
});

it('does not speak of other parts when all of them have lessons', () => {
  const first = makeSummary({ ...LONG, part: 1 });
  const second = makeSummary({ ...LONG, id: 'run2', part: 2 });
  expect(textAfterDeletion(first, [first, second], false)).toBe('It will not come up again.');
});
