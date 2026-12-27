import { expect, it } from 'vitest';
import type { FidelityIssue } from '../../api/types';
import { makeDraft, makeGrade } from '../../test/helpers';
import { markProblems } from './draftMarks';

const facts = (numbers: string[], names: string[] = []) => {
  return { draft: 1, passed: false, numbers, names, problems: [] };
};
const quote = (draft_quote: string): FidelityIssue => {
  return { kind: 'claim', source_quote: '', draft_quote, explanation: '', severity: 'major' };
};
const marked = (draft: Parameters<typeof makeDraft>[0]) => {
  return markProblems(makeDraft(draft)).parts.map((p) => (p.marked ? `[${p.text}]` : p.text));
};

it('marks what each check named, every time it is in the text', () => {
  const surface = { word: '斡旋', surface: '斡旋', level: 'N1', count: 2 };
  const draft = {
    text: '千葉で斡旋。斡旋は終わった。',
    facts: facts([], ['千葉']),
    grade: makeGrade({ offending_words: [{ ...surface, reason: 'two_or_more_above' }] }),
    fidelity: { draft: 1, passed: false, issues: [quote('終わった')], problems: [] },
  };
  expect(marked(draft)).toEqual([
    '[千葉]',
    'で',
    '[斡旋]',
    '。',
    '[斡旋]',
    'は',
    '[終わった]',
    '。',
  ]);
});

it('joins marks that overlap', () => {
  const issues = [quote('電車が来た'), quote('来た。')];
  const fidelity = { draft: 1, passed: false, issues, problems: [] };
  expect(marked({ text: '電車が来た。雨。', fidelity })).toEqual(['[電車が来た。]', '雨。']);
});

it('does not mark a number inside a longer one', () => {
  expect(marked({ text: '13人と3人。', facts: facts(['3']) })).toEqual(['13人と', '[3]', '人。']);
});

it('finds a number the draft writes with full-width digits', () => {
  expect(marked({ text: '箱が２万個。', facts: facts(['2万']) })).toEqual([
    '箱が',
    '[２万]',
    '個。',
  ]);
});

it('lists what is not in the text, but not an omission, which has no quote', () => {
  const issues = [quote(''), quote('別の文')];
  const draft = makeDraft({ fidelity: { draft: 1, passed: false, issues, problems: [] } });
  expect(markProblems(draft)).toEqual({
    parts: [{ text: draft.text, marked: false }],
    missing: ['別の文'],
  });
});

it('marks a long sentence that a warning names', () => {
  const grade = makeGrade({
    warnings: ['Long sentence (78 characters, over 70): 電車が来た。', 'Hard words: 雨'],
  });
  expect(marked({ text: '電車が来た。雨。', grade })).toEqual(['[電車が来た。]', '雨。']);
  expect(markProblems(makeDraft({ text: '雨。', grade })).missing).toEqual([]);
});
