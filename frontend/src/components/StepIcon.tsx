import { classNames } from '../utils/classNames';
import styles from './StepIcon.module.css';

export type StepIconState = 'done' | 'active' | 'stopped' | 'pending' | 'skipped';

const ICONS: Record<StepIconState, string> = {
  done: '✓',
  active: '···',
  stopped: '✗',
  pending: '',
  skipped: '–',
};

interface StepIconProps {
  state: StepIconState;
}

/** Hidden from screen readers, so the state must also be there in words. */
export const StepIcon = ({ state }: StepIconProps) => {
  return (
    <span aria-hidden="true" className={classNames(styles.icon, styles[state])}>
      {ICONS[state]}
    </span>
  );
};
