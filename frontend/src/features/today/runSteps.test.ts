import { expect, it } from 'vitest';
import { node, progress } from '../../test/helpers';
import { runSteps } from './runSteps';

const states = (
  events: Parameters<typeof runSteps>[0],
  target_level = 'N3',
  source = 'wikinews',
  is_remake = false,
) =>
  Object.fromEntries(
    runSteps(events, { source, target_level, is_remake }).map((step) => [step.node, step.state]),
  );

it('follows the steps as they start and end, whatever the messages say', () => {
  expect(states([])).toMatchObject({ curator: 'active', split: 'pending' });
  const events = [
    node('curator', 'started'),
    node('curator', 'done'),
    node('split', 'started'),
    progress('split', 'finalize: done'),
  ];
  expect(states(events)).toMatchObject({ curator: 'done', split: 'active', simplifier: 'pending' });
  events.push(node('split', 'done'));
  expect(states(events)).toMatchObject({ split: 'done', simplifier: 'active' });
});

it('sets later steps back when a new draft starts', () => {
  const events = [node('grader', 'done'), node('simplifier', 'started')];
  expect(states(events)).toMatchObject({
    split: 'done',
    simplifier: 'active',
    guardrail: 'pending',
    grader: 'pending',
  });
});

it('shows the steps before a resumed one as done', () => {
  expect(states([node('translator', 'started')])).toMatchObject({
    curator: 'done',
    fidelity: 'done',
    translator: 'active',
  });
});

it('leaves out the adaptation at N1', () => {
  const steps = states([node('split', 'done')], 'N1');
  expect(steps).toMatchObject({ split: 'done', translator: 'active' });
  expect(steps).not.toHaveProperty('simplifier');
});

it('only picks and downloads a Tadoku book', () => {
  const events = [node('pick_book', 'done'), node('package', 'started')];
  expect(states(events, 'N3', 'tadoku')).toEqual({ pick_book: 'done', package: 'active' });
});

it('skips the steps that choose the text in a remake', () => {
  const skipped = { curator: 'skipped', content_check: 'skipped', split: 'skipped' };
  expect(states([], 'N3', 'wikinews', true)).toMatchObject({
    ...skipped,
    simplifier: 'active',
    guardrail: 'pending',
  });
  expect(states([], 'N1', 'wikinews', true)).toMatchObject({ ...skipped, translator: 'active' });
  expect(states([node('translator', 'done')], 'N3', 'wikinews', true)).toMatchObject({
    ...skipped,
    translator: 'done',
    annotate: 'active',
  });
});
