import { expect, it } from 'vitest';
import { makeDraft, makeGrade, makeMaking, makeRun, stopped } from '../../test/helpers';
import { describeStep, describeStop } from './runPosition';

const unchecked = { facts: null, grade: null, fidelity: null };
const failed = makeDraft({ grade: makeGrade({ passed: false }), fidelity: null });

it('names the draft a step works on', () => {
  expect(describeStep('split', [])).toBe('Splitting the text');
  expect(describeStep('simplifier', [failed])).toBe('Draft 2: simplifying');
  const drafts = [failed, makeDraft({ ...unchecked, index: 2 })];
  expect(describeStep('grader', drafts)).toBe('Draft 2: checking the level');
});

it('names the draft of the fidelity check only if it is the last one', () => {
  const passed = makeDraft({ index: 2, fidelity: null });
  expect(describeStep('fidelity', [failed, passed])).toMatch(/^Draft 2: /);
  // After the last draft failed, the server picks an earlier one.
  expect(describeStep('fidelity', [passed, failed])).toBe('Checking the fidelity to the original');
});

it('says where a run stopped', () => {
  const run = makeRun(stopped('interrupted'));
  const at = (next_node: string, drafts = [failed]) =>
    describeStop(makeMaking({ run, next_node, drafts }));
  expect(at('grader')).toBe('draft 1, level check');
  expect(at('simplifier')).toBe('draft 2');
  expect(at('translator')).toBe('the step "Translate"');
});
