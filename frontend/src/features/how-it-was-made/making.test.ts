import { expect, it } from 'vitest';
import {
  makeCall,
  makeDraft,
  makeGrade,
  makeMaking,
  makeRun,
  paused,
  READY,
  RUNNING,
  stopped,
} from '../../test/helpers';
import { allSteps, firstToShow, madeSteps, sentBack } from './making';

type Changes = Parameters<typeof makeMaking>[0];

const states = (changes: Changes) => {
  return Object.fromEntries(allSteps(madeSteps(makeMaking(changes))).map((s) => [s.id, s.state]));
};
const tooHard = makeDraft({ chosen: false, grade: makeGrade({ passed: false }), fidelity: null });

it('has every step done for a finished run, with its own requests', () => {
  const calls = [
    makeCall({ node: 'curator' }),
    makeCall({ node: 'grammar_check', draft: 1 }),
    makeCall({ node: 'grammar_check', draft: 2 }),
    makeCall({ node: 'grammar_check', draft: 2 }),
  ];
  const drafts = [tooHard, makeDraft({ index: 2 })];
  const steps = allSteps(madeSteps(makeMaking({ drafts, llm_calls: calls })));
  expect(steps.filter((s) => s.calls.length > 0).map((s) => [s.id, s.calls.length])).toEqual([
    ['curator', 1],
    ['grader-1', 1],
    ['grader-2', 2],
  ]);
  expect(states({ drafts })).toMatchObject({
    curator: 'done',
    'simplifier-1': 'done',
    'guardrail-1': 'passed',
    'grader-1': 'failed',
    'fidelity-1': 'pending',
    'fidelity-2': 'passed',
    finalize: 'done',
  });
});

it('marks the step that was next when the run stopped', () => {
  const run = makeRun(stopped('failed'));
  expect(states({ run, next_node: 'translator' })).toMatchObject({
    'fidelity-1': 'passed',
    translator: 'stopped',
    annotate: 'pending',
  });
});

it('has a row for the draft that is being written', () => {
  const run = makeRun(paused('2026-12-19T08:00:00Z'));
  expect(states({ run, next_node: 'simplifier', drafts: [tooHard] })).toMatchObject({
    'grader-1': 'failed',
    'simplifier-2': 'stopped',
    'guardrail-2': 'pending',
    translator: 'pending',
  });
});

it('marks no draft if it is not known which one is being checked', () => {
  const run = makeRun(RUNNING);
  const checked = { run, next_node: 'fidelity' };
  const passed = makeDraft({ index: 2, chosen: false, fidelity: null });
  expect(states({ ...checked, drafts: [tooHard, passed] })).toMatchObject({
    'fidelity-1': 'pending',
    'fidelity-2': 'active',
  });
  expect(Object.values(states({ ...checked, drafts: [tooHard] }))).not.toContain('active');
});

it('keeps the verdicts if no draft could be used', () => {
  const run = makeRun(stopped('failed', false));
  const fidelity = { draft: 1, passed: false, issues: [], problems: [] };
  expect(states({ run, drafts: [{ ...tooHard, fidelity }] })).toMatchObject({
    split: 'done',
    'fidelity-1': 'failed',
    translator: 'pending',
  });
});

it('is at the first step if nothing is stored yet', () => {
  expect(states({ run: makeRun(RUNNING), drafts: [] })).toEqual({
    curator: 'active',
    content_check: 'pending',
    split: 'pending',
    translator: 'pending',
    annotate: 'pending',
    speech: 'pending',
    finalize: 'pending',
  });
});

it('shows first where the run stopped, then what failed', () => {
  const first = (changes: Changes) => firstToShow(madeSteps(makeMaking(changes)))?.id;
  const run = makeRun(stopped('failed'));
  expect(first({ run, next_node: 'translator', drafts: [tooHard] })).toBe('translator');
  expect(first({ drafts: [tooHard, makeDraft({ index: 2 })] })).toBe('grader-1');
  expect(first({})).toBe('curator');
});

it('says why a draft was sent back', () => {
  const reason = (draft: ReturnType<typeof makeDraft>) => {
    const [row] = madeSteps(makeMaking({ drafts: [draft] })).rows;
    return row && sentBack(row);
  };
  const issue = { phrase: 'x', pattern: '〜べく', level: 'N1', suggestion: '' };
  const grade = makeGrade({ passed: false, offending_grammar: [issue] });
  expect(reason(makeDraft({ grade, fidelity: null }))).toEqual({
    node: 'grader',
    text: 'Level check failed: back to Simplify with 1 grammar problem',
  });
  const facts = { draft: 1, passed: false, numbers: [], names: [], problems: [] };
  expect(reason(makeDraft({ facts, grade, fidelity: null }))?.text).toBe(
    'Fact check and level check failed: back to Simplify with the problems found',
  );
  const fidelity = { draft: 1, passed: false, issues: [], problems: [] };
  expect(reason(makeDraft({ fidelity }))?.node).toBe('fidelity');
  // Its fidelity was checked only after the last draft.
  expect(reason(makeDraft({ grade, fidelity }))?.node).toBe('grader');
  expect(reason(makeDraft())).toBeNull();
});

it('has the steps that a remake skips as skipped, and shows another one first', () => {
  const run = makeRun(READY, { is_remake: true });
  expect(states({ run })).toMatchObject({
    curator: 'skipped',
    content_check: 'skipped',
    split: 'skipped',
    'simplifier-1': 'done',
    finalize: 'done',
  });
  expect(firstToShow(madeSteps(makeMaking({ run })))?.id).toBe('simplifier-1');
});
