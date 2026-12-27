import { classNames } from '../../utils/classNames';
import { modelsOf, usesOf, type MadeStep } from './making';
import styles from './StepNode.module.css';
import { STEP_STATES } from './stepStates';

interface StepNodeProps {
  step: MadeStep;
  selected: boolean;
  onSelect: (id: string) => void;
}

/** A step in the graph. Its details are shown below the graph once it is selected. */
export const StepNode = ({ step, selected, onSelect }: StepNodeProps) => {
  const { sign, word } = STEP_STATES[step.state];
  const name = step.draft === null ? step.name : `${step.name}, draft ${step.draft}`;
  const uses = usesOf(step);
  return (
    <button
      type="button"
      aria-pressed={selected}
      aria-label={`${name}: ${word}${uses && `, ${uses}`}`}
      className={classNames(styles.node, styles[step.state])}
      onClick={() => onSelect(step.id)}
    >
      <span className={styles.name}>{step.name}</span>
      <span className={styles.state}>
        <span className={styles.sign}>{sign}</span>
        {word}
      </span>
      <span className={styles.model}>{modelsOf(step.calls).join(', ')}</span>
    </button>
  );
};
