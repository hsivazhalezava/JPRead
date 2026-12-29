import { expect, it } from 'vitest';
import { makeDraft, makeGrade, makeMaking, makeRun, RUNNING, stopped } from '../test/helpers';
import { currentNode, describeStop } from './pipeline';

const failed = makeDraft({ grade: makeGrade({ passed: false }), fidelity: null });

it('says where a run stopped', () => {
  const run = makeRun(stopped('interrupted'));
  const at = (next_node: string, drafts = [failed]) =>
    describeStop(makeMaking({ run, next_node, drafts }));
  expect(at('grader')).toBe('draft 1, level check');
  expect(at('simplifier')).toBe('draft 2');
  expect(at('translator')).toBe('the step "Translate"');
});

it('has a remake at its first step that is not skipped, before anything is stored', () => {
  const at = (target_level: string) => {
    const run = makeRun(RUNNING, { is_remake: true, target_level });
    return currentNode(makeMaking({ run, drafts: [] }));
  };
  expect(at('N3')).toBe('simplifier');
  expect(at('N1')).toBe('translator');
});
