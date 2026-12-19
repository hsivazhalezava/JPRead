import type { LessonStep } from '../../api/types';

export const STEP_NAMES: Record<LessonStep, string> = {
  listen: 'Listen',
  read: 'Read',
  translate: 'Translate',
};

interface StepNavProps {
  steps: readonly LessonStep[];
  step: LessonStep;
  onStepChange: (step: LessonStep) => void;
}

export const StepNav = ({ steps, step, onStepChange }: StepNavProps) => {
  return (
    <nav aria-label="Lesson steps">
      {steps.map((s, i) => (
        <button
          key={s}
          type="button"
          aria-current={s === step ? 'step' : undefined}
          disabled={s === step}
          onClick={() => onStepChange(s)}
        >
          {i + 1}. {STEP_NAMES[s]}
        </button>
      ))}
    </nav>
  );
};

/** Nothing at the last step. */
export const NextStep = ({ steps, step, onStepChange }: StepNavProps) => {
  const next = steps[steps.indexOf(step) + 1];
  if (!next) return null;
  return (
    <p>
      <button type="button" onClick={() => onStepChange(next)}>
        Next: {STEP_NAMES[next]}
      </button>
    </p>
  );
};
