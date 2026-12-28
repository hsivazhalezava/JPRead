import { Source, type LessonSummary } from '../../api/types';

/** What happens to the text of the lessons that are deleted. */
export const textAfterDeletion = (
  lesson: LessonSummary,
  lessons: LessonSummary[],
  offerAgain: boolean,
): string => {
  const isPasted = lesson.source === Source.PASTE;
  if (offerAgain) {
    const start = lesson.parts_total > 1 ? ', from its first part' : '';
    return isPasted
      ? `The text you pasted is kept and waits for a new lesson${start}.`
      : `It can become a new lesson${start}.`;
  }
  const text = isPasted ? 'The text you pasted is erased too.' : 'It will not come up again.';
  const partsMade = new Set(lessons.map(({ part }) => part)).size;
  return partsMade < lesson.parts_total ? `${text} Its other parts will not be made.` : text;
};
