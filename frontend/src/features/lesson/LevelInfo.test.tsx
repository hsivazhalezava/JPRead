import { render, screen } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { expect, it } from 'vitest';
import type { GradeReport } from '../../api/types';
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
  // The N1 word too, although the limits allow it.
  expect(screen.getByText('抗議 (N1)、引き上げ (N2)')).toBeVisible();
  expect(screen.getByText(/2 words above N3/)).toBeVisible();
  expect(screen.getByText(/not an official JLPT level/)).toBeVisible();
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
  expect(await screen.findByText(/Not counted/)).toHaveTextContent(
    'Not counted, because you know them: 〜ざるを得ない (grammar)',
  );
});

const knownWords = [
  { word: '握手', surface: '握手', level: 'N2' },
  { word: '競泳', surface: '競泳', level: null },
];

const openWhy = async (grade: Partial<GradeReport>, level = 'N3') => {
  answer('/runs/run1/making', makeMaking({ drafts: [makeDraft({ grade: makeGrade(grade) })] }));
  render(<LevelInfo lesson={makeLesson({ estimated_level: level })} />);
  await userEvent.click(screen.getByRole('button', { name: `Why about ${level}?` }));
  await screen.findByRole('list');
};

it('names the known words that were not counted, in one line with the grammar', async () => {
  const pattern = { phrase: '食べた後', pattern: '〜た後', level: 'N4', suggestion: '' };
  await openWhy({ known_words: knownWords, known_grammar: [pattern] });
  expect(screen.getByText(/Not counted/)).toHaveTextContent(
    'Not counted, because you know them: 握手 (N2)、競泳 (words), 〜た後 (grammar)',
  );
  expect(screen.queryByText(/For most learners/)).not.toBeInTheDocument();
});

it('says that a text is harder for learners who do not know its words', async () => {
  await openWhy({ estimated_level: 'N2', known_words: knownWords }, 'N2');
  expect(screen.getByText(/For most learners this text is about N2/)).toHaveTextContent(
    'It passed the check for N3',
  );
});

it.each([
  { why: 'the draft failed', grade: { passed: false, known_words: knownWords } },
  { why: 'nothing in it is known', grade: {} },
])('does not say so if $why', async ({ grade }) => {
  await openWhy({ estimated_level: 'N2', ...grade }, 'N2');
  expect(screen.queryByText(/For most learners/)).not.toBeInTheDocument();
});
