import { render, screen } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { expect, it } from 'vitest';
import { answer, makeDraft, makeGrade, makeLesson, makeMaking } from '../../test/helpers';
import { LevelInfo } from './LevelInfo';

it('gives the reasons for the level of the draft that was used', async () => {
  answer(
    '/runs/run1/making',
    makeMaking({
      drafts: [
        makeDraft({ chosen: false, grade: makeGrade({ coverage: 0.5 }) }),
        makeDraft({
          index: 2,
          grade: makeGrade({
            next_level_words: ['引き上げ'],
            words_above: [
              { word: '抗議', surface: '抗議', level: 'N1', steps: 2, topic: false },
              { word: '引き上げる', surface: '引き上げ', level: 'N2', steps: 1, topic: false },
            ],
          }),
        }),
      ],
    }),
  );
  render(<LevelInfo lesson={makeLesson()} />);
  expect(screen.getByText('about N3')).toBeVisible();
  await userEvent.click(screen.getByRole('button', { name: 'Why about N3?' }));
  expect(await screen.findByText(/94% of the words/)).toBeVisible();
  // Each word once, and the N1 word too, although the limits allow it.
  expect(screen.getByText('抗議 (N1)、引き上げ (N2)')).toBeVisible();
  expect(screen.getByText(/2 words above N3/)).toBeVisible();
  expect(screen.getByText(/not an official JLPT level/)).toBeVisible();
});

it('still lists the words of a lesson made before every word was recorded', async () => {
  const grade = makeGrade({
    words_above: null,
    next_level_words: ['引き上げ'],
    offending_words: [
      { word: '抗議', surface: '抗議', level: 'N1', count: 1, reason: 'two_or_more_above' },
      {
        word: '引き上げる',
        surface: '引き上げ',
        level: 'N2',
        count: 1,
        reason: 'next_level_over_limit',
      },
    ],
  });
  answer('/runs/run1/making', makeMaking({ drafts: [makeDraft({ grade })] }));
  render(<LevelInfo lesson={makeLesson()} />);
  await userEvent.click(screen.getByRole('button', { name: 'Why about N3?' }));
  expect(await screen.findByText('引き上げ、抗議')).toBeVisible();
});

it('lists the grammar above the level that was allowed', async () => {
  const issue = { phrase: '雨に加え', level: 'N2', suggestion: '雨と' };
  const grade = makeGrade({ next_level_grammar: [{ ...issue, pattern: '〜に加え' }] });
  answer('/runs/run1/making', makeMaking({ drafts: [makeDraft({ grade })] }));
  render(<LevelInfo lesson={makeLesson()} />);
  await userEvent.click(screen.getByRole('button', { name: 'Why about N3?' }));
  expect(await screen.findByText(/Grammar of about N2/)).toHaveTextContent('〜に加え');
});

it('names the known grammar that was not counted', async () => {
  const issue = { phrase: '行かざるを得ない', level: 'N1', suggestion: '行くしかない' };
  const grade = makeGrade({ known_grammar: [{ ...issue, pattern: '〜ざるを得ない' }] });
  answer('/runs/run1/making', makeMaking({ drafts: [makeDraft({ grade })] }));
  render(<LevelInfo lesson={makeLesson()} />);
  await userEvent.click(screen.getByRole('button', { name: 'Why about N3?' }));
  expect(await screen.findByText(/Grammar you know, not counted/)).toHaveTextContent(
    'Grammar you know, not counted: 〜ざるを得ない',
  );
});
