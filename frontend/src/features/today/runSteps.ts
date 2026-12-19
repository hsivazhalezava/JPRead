import { Source, type Run, type RunEvent } from '../../api/types';

export interface PipelineStep {
  node: string;
  name: string;
}

/** The graph's nodes in order (backend/digest/graph/build.py). */
const PIPELINE: PipelineStep[] = [
  { node: 'curator', name: 'Pick article' },
  { node: 'content_check', name: 'Topic check' },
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
/** Skipped at N1, which keeps the original text. */
const ADAPTATION = ['simplifier', 'guardrail', 'grader', 'fidelity'];

export type StepState = 'done' | 'active' | 'pending';

export interface RunStep extends PipelineStep {
  state: StepState;
}

type RunKind = Pick<Run, 'source' | 'target_level'>;

const pipelineOf = ({ source, target_level }: RunKind): PipelineStep[] => {
  if (source === Source.TADOKU) return BOOK_PIPELINE;
  if (target_level === 'N1') return PIPELINE.filter((s) => !ADAPTATION.includes(s.node));
  return PIPELINE;
};

const stateAt = (position: number, active: number): StepState => {
  if (position < active) return 'done';
  return position === active ? 'active' : 'pending';
};

/** State of each step, from the events so far. A new draft sets the steps after it back. */
export const runSteps = (events: RunEvent[], run: RunKind): RunStep[] => {
  const steps = pipelineOf(run);
  let active = 0;
  for (const event of events) {
    if (event.type !== 'node') continue;
    const position = steps.findIndex((s) => s.node === event.node);
    if (position !== -1) active = event.state === 'done' ? position + 1 : position;
  }
  return steps.map((step, i) => ({ ...step, state: stateAt(i, active) }));
};
