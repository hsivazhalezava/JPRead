import { expect, it } from 'vitest';
import { makeDraft, makeGrade, makeMaking, makeRun, READY, stopped } from '../../test/helpers';
import { graphEdges } from './graphEdges';
import { madeSteps } from './making';

const kinds = (changes: Parameters<typeof makeMaking>[0], rows = 3) => {
  const edges = graphEdges(madeSteps(makeMaking(changes)), rows);
  return Object.fromEntries(edges.map((edge) => [edge.id, edge.kind]));
};
const tooHard = makeDraft({ chosen: false, grade: makeGrade({ passed: false }), fidelity: null });

it('draws the path that was taken, and the way back to the next draft', () => {
  expect(kinds({ drafts: [tooHard, makeDraft({ index: 2 })] })).toMatchObject({
    enter: 'taken',
    'fidelity-1': 'notTaken',
    'back-1': 'back',
    'fidelity-2': 'taken',
    exit: 'taken',
    finalize: 'taken',
  });
});

it('does not leave the drafts if the run stopped there', () => {
  const run = makeRun(stopped('failed'));
  const edges = kinds({ run, drafts: [tooHard], next_node: 'simplifier' });
  expect(edges).toMatchObject({ 'back-1': 'back', 'guardrail-2': 'notTaken', exit: 'notTaken' });
});

it('leaves from the row of the draft that was used', () => {
  const drafts = [makeDraft(), { ...tooHard, index: 2 }, { ...tooHard, index: 3 }];
  const edges = graphEdges(madeSteps(makeMaking({ drafts })), 3);
  const startHeight = (id: string) => edges.find((edge) => edge.id === id)?.points[0]?.[1];
  expect(startHeight('exit')).toBe(startHeight('fidelity-1'));
});

it('goes through at N1', () => {
  const run = { ...makeRun(READY), target_level: 'N1' };
  expect(kinds({ run, drafts: [] }, 0)).toMatchObject({ enter: 'taken', exit: 'taken' });
});

it('does not go through the steps that a remake skips', () => {
  const run = makeRun(READY, { is_remake: true });
  expect(kinds({ run })).toMatchObject({
    content_check: 'notTaken',
    split: 'notTaken',
    enter: 'taken',
    finalize: 'taken',
  });
});
