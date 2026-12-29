import type { RunEvent } from '../../api/types';
import { isSkipped, pipelineOf, type PipelineStep, type RunKind } from '../../utils/pipeline';

export type StepState = 'done' | 'active' | 'pending' | 'skipped';

export interface RunStep extends PipelineStep {
  state: StepState;
}

const stateAt = (position: number, active: number): StepState => {
  if (position < active) return 'done';
  return position === active ? 'active' : 'pending';
};

/** State of each step, from the events so far. A new draft sets the steps after it back. */
export const runSteps = (events: RunEvent[], run: RunKind): RunStep[] => {
  const steps = pipelineOf(run);
  let active = steps.findIndex((step) => !isSkipped(step.node, run));
  for (const event of events) {
    if (event.type !== 'node') continue;
    const position = steps.findIndex((s) => s.node === event.node);
    if (position !== -1) active = event.state === 'done' ? position + 1 : position;
  }
  return steps.map((step, i) => ({
    ...step,
    state: isSkipped(step.node, run) ? 'skipped' : stateAt(i, active),
  }));
};
