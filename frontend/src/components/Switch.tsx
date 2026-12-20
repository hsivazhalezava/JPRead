import type { ReactNode, Ref } from 'react';
import styles from './Switch.module.css';

interface SwitchProps {
  ref?: Ref<HTMLButtonElement>;
  checked: boolean;
  onChange: (checked: boolean) => void;
  disabled?: boolean;
  /** Id of the text that says why it is disabled. */
  describedBy?: string;
  children: ReactNode;
}

export const Switch = ({
  ref,
  checked,
  onChange,
  disabled = false,
  describedBy,
  children,
}: SwitchProps) => {
  return (
    <button
      ref={ref}
      type="button"
      role="switch"
      aria-checked={checked}
      aria-describedby={describedBy}
      disabled={disabled}
      className={styles.switch}
      onClick={() => onChange(!checked)}
    >
      <span className={styles.track} />
      {children}
    </button>
  );
};
