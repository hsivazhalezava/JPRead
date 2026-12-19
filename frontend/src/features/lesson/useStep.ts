import { useSearchParams } from 'react-router';
import type { LessonStep } from '../../api/types';

const PARAM = 'step';

/** The open step of a lesson, kept in the address. Without one there, the step it was left at. */
export const useStep = (
  steps: readonly LessonStep[],
  lastStep: LessonStep | null,
): [LessonStep, (step: LessonStep) => void] => {
  const [params, setParams] = useSearchParams();
  const inAddress = steps.find((s) => s === params.get(PARAM));
  const step = inAddress ?? steps.find((s) => s === lastStep) ?? 'listen';
  return [step, (to) => void setParams({ [PARAM]: to }, { replace: true })];
};
