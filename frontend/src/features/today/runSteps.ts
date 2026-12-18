import type { Run, RunEvent } from '../../api/types';
import { Source } from '../../api/types';

export interface PipelineStep {
  node: string;
  name: string;
}

/** The graph's nodes in order (backend/digest/graph/build.py). */
export const PIPELINE: PipelineStep[] = [
  { node: 'curator', name: 'Pick article' },
  { node: 'split', name: 'Split' },
  { node: 'simplifier', name: 'Simplify' },
  { node: 'guardrail', name: 'Fact check' },
  { node: 'grader', name: 'Level check' },
  { node: 'fidelity', name: 'Fidelity check' },
  { node: 'translator', name: 'Translate' },
  { node: 'annotate', name: 'Furigana' },
  { node: 'speech', name: 'Audio' },
  { node: 'finalize', name: 'Save' },
];
/** A Tadoku book only has to be downloaded. */
const BOOK_PIPELINE: PipelineStep[] = [
  { node: 'pick_book', name: 'Pick book' },
  { node: 'package', name: 'Download' },
];
const ADAPTATION = ['simplifier', 'guardrail', 'grader', 'fidelity']; // skipped at N1

export type StepState = 'done' | 'active' | 'pending';

export interface RunStep extends PipelineStep {
  state: StepState;
}

/** State of each step, from the events so far. A new draft sets the steps after it back. */
export const runSteps = (
  events: RunEvent[],
  run: Pick<Run, 'source' | 'target_level'>,
): RunStep[] => {
  const steps =
    run.source === Source.TADOKU
      ? BOOK_PIPELINE
      : PIPELINE.filter((s) => run.target_level !== 'N1' || !ADAPTATION.includes(s.node));
  let active = 0;
  for (const event of events) {
    if (event.type !== 'node') continue;
    const position = steps.findIndex((s) => s.node === event.node);
    if (position !== -1) active = event.state === 'done' ? position + 1 : position;
  }
  return steps.map((step, i) => ({
    ...step,
    state: i < active ? 'done' : i === active ? 'active' : 'pending',
  }));
};
