import { expect, it } from 'vitest';
import { makeDraft, makeGrade } from '../../test/helpers';
import { draftResult, fixedInNext } from './drafts';

const hard = (word: string, level = 'N1', steps = 2, topic = false) => ({
  word,
  surface: word,
  level,
  steps,
  topic,
});

it('lists the problems the next draft no longer has', () => {
  const first = makeDraft({
    facts: { draft: 1, passed: false, numbers: ['2万', '3'], names: ['千'], problems: [] },
    grade: makeGrade({ unlisted_share: 0.2 }),
  });
  const next = makeDraft({
    index: 2,
    facts: { draft: 2, passed: false, numbers: ['3'], names: [], problems: [] },
  });
  expect(fixedInNext(first, next)).toEqual([
    'Number 2万',
    'Name 千',
    'Too many words outside the JLPT lists',
  ]);
});

it('lists the hard words that are gone, not those the next draft keeps within the limit', () => {
  // Five N1 words with three allowed: the report names the last two, but the draft drops others.
  const over = (word: string) => ({
    word,
    surface: word,
    level: 'N1',
    count: 1,
    reason: 'two_or_more_above' as const,
  });
  const first = makeDraft({
    grade: makeGrade({
      offending_words: [over('捜索'), over('斡旋')],
      words_above: [
        ...['偽造', '失脚', '妥結', '捜索', '斡旋'].map((word) => hard(word)),
        hard('裁判', 'N1', 2, true), // a topic word did not count
        hard('住民', 'N2', 1), // nor did the next level, which was within its limit
      ],
    }),
  });
  const kept = ['妥結', '捜索', '斡旋'].map((word) => hard(word));
  const next = makeDraft({ index: 2, grade: makeGrade({ words_above: kept }) });
  expect(fixedInNext(first, next)).toEqual(['Word 偽造 (N1)', 'Word 失脚 (N1)']);

  const old = makeDraft({ index: 2, grade: makeGrade({ words_above: null }) });
  expect(fixedInNext(first, old)).toEqual([]);
});

it('claims nothing about a check the next draft did not get', () => {
  const issue = {
    kind: 'date',
    source_quote: '2008年',
    draft_quote: '2018年',
    explanation: '',
    severity: 'major' as const,
  };
  const grammar = { phrase: 'x', pattern: '〜べく', level: 'N1' as const, suggestion: '' };
  const first = makeDraft({
    grade: makeGrade({ offending_grammar: [grammar] }),
    fidelity: { draft: 1, passed: false, issues: [issue], problems: [] },
  });
  const unchecked = makeDraft({ index: 2, grade: makeGrade({ stage: 'code' }), fidelity: null });
  expect(fixedInNext(first, unchecked)).toEqual([]);
  expect(fixedInNext(first, makeDraft({ index: 2 }))).toEqual([
    'Grammar 〜べく (N1)',
    'Meaning (date): 2018年',
  ]);
});

it('does not call grammar fixed that is within the limit now', () => {
  const grammar = { phrase: 'x', pattern: '〜に加え', level: 'N2' as const, suggestion: '' };
  const first = makeDraft({ grade: makeGrade({ offending_grammar: [grammar] }) });
  const next = makeDraft({ index: 2, grade: makeGrade({ next_level_grammar: [grammar] }) });
  expect(fixedInNext(first, next)).toEqual([]);
});

it('says the result of a draft in words', () => {
  const failed = { draft: 1, passed: false, numbers: [], names: [], problems: [] };
  const grade = makeGrade({ passed: false });
  expect(draftResult(makeDraft())).toEqual({ text: 'passed', tone: 'ok' });
  expect(draftResult(makeDraft({ grade })).text).toBe('level failed, used');
  expect(draftResult(makeDraft({ grade, facts: failed, chosen: false })).text).toBe(
    'facts, level failed',
  );
  const unchecked = { chosen: false, facts: null, grade: null, fidelity: null };
  expect(draftResult(makeDraft(unchecked)).text).toBe('not checked');
  expect(draftResult(makeDraft({ ...unchecked, grade: makeGrade() })).text).toBe(
    'not fully checked',
  );
});
