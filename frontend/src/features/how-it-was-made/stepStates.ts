import type { StepState } from './making';

interface StateWords {
  sign: string;
  word: string;
}

/** The colours are in StepState.module.css. */
export const STEP_STATES: Record<StepState, StateWords> = {
  done: { sign: '✓', word: 'Done' },
  passed: { sign: '✓', word: 'Passed' },
  failed: { sign: '✗', word: 'Failed' },
  active: { sign: '…', word: 'Working' },
  stopped: { sign: '■', word: 'Stopped here' },
  skipped: { sign: '–', word: 'Skipped' },
  pending: { sign: '○', word: 'Not reached' },
};
