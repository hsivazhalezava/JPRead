import { expect, it } from 'vitest';
import { makeDraft, makeGrade, makeMaking, makeRun, stopped } from '../test/helpers';
import { describeStop } from './pipeline';

const failed = makeDraft({ grade: makeGrade({ passed: false }), fidelity: null });

it('says where a run stopped', () => {
  const run = makeRun(stopped('interrupted'));
  const at = (next_node: string, drafts = [failed]) =>
    describeStop(makeMaking({ run, next_node, drafts }));
  expect(at('grader')).toBe('draft 1, level check');
  expect(at('simplifier')).toBe('draft 2');
  expect(at('translator')).toBe('the step "Translate"');
});
