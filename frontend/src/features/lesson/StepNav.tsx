import type { LessonStep } from '../../api/types';
import { Button } from '../../components/Button';
import { Tab, TabBar } from '../../components/Tabs';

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
      <TabBar>
        {steps.map((s, i) => (
          <Tab
            key={s}
            aria-current={s === step ? 'step' : undefined}
            disabled={s === step}
            onClick={() => onStepChange(s)}
          >
            {i + 1}. {STEP_NAMES[s]}
          </Tab>
        ))}
      </TabBar>
    </nav>
  );
};

/** Nothing at the last step. */
export const NextStep = ({ steps, step, onStepChange }: StepNavProps) => {
  const next = steps[steps.indexOf(step) + 1];
  if (!next) return null;
  return (
    <p>
      <Button onClick={() => onStepChange(next)}>Next: {STEP_NAMES[next]}</Button>
    </p>
  );
};
