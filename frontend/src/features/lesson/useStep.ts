import { useSearchParams } from 'react-router';

export type Step = 'listen' | 'read' | 'translate';

const PARAM = 'step';

/** The open step of a lesson, kept in the address. Listen if the lesson has no such step. */
export const useStep = (steps: readonly Step[]): [Step, (step: Step) => void] => {
  const [params, setParams] = useSearchParams();
  const step = steps.find((s) => s === params.get(PARAM)) ?? 'listen';
  return [step, (to) => void setParams({ [PARAM]: to }, { replace: true })];
};
