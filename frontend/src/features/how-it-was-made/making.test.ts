import { expect, it } from 'vitest';
import {
  makeCall,
  makeDraft,
  makeMaking,
  makeRun,
  paused,
  RUNNING,
  stopped,
} from '../../test/helpers';
import { madeSteps } from './making';

const states = (changes: Parameters<typeof makeMaking>[0]) => {
  return Object.fromEntries(madeSteps(makeMaking(changes)).map((s) => [s.node, s.state]));
};

it('has every step done for a finished run, with its own requests', () => {
  const steps = madeSteps(makeMaking({ llm_calls: [makeCall({ node: 'grammar_check' })] }));
  expect(new Set(steps.map((s) => s.state))).toEqual(new Set(['done']));
  expect(steps.filter((s) => s.calls.length > 0).map((s) => s.node)).toEqual(['grader']);
});

it('marks the step that was next when the run stopped', () => {
  const run = makeRun(stopped('failed'));
  expect(states({ run, next_node: 'translator' })).toMatchObject({
    fidelity: 'done',
    translator: 'stopped',
    annotate: 'pending',
  });
});

it('keeps the checks of earlier drafts as done while another draft is written', () => {
  const run = makeRun(paused('2026-12-19T08:00:00Z'));
  const drafts = [makeDraft({ chosen: false, fidelity: null })];
  expect(states({ run, next_node: 'simplifier', drafts })).toMatchObject({
    simplifier: 'stopped',
    guardrail: 'done',
    grader: 'done',
    fidelity: 'pending',
  });
});

it('ends at the last check if no draft could be used', () => {
  const run = makeRun(stopped('failed', false));
  const draft = makeDraft({ chosen: false });
  expect(states({ run, drafts: [draft] })).toMatchObject({ fidelity: 'stopped' });
  expect(states({ run, drafts: [{ ...draft, fidelity: null }] })).toMatchObject({
    guardrail: 'stopped',
    translator: 'pending',
  });
});

it('is at the first step if nothing is stored yet', () => {
  expect(states({ run: makeRun(RUNNING), drafts: [] })).toMatchObject({
    curator: 'active',
    split: 'pending',
  });
});
