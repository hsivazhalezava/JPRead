import { useId, type ReactNode } from 'react';
import styles from './Field.module.css';

interface ControlProps {
  id: string;
  className: string | undefined;
  'aria-describedby': string | undefined;
}

interface FieldProps {
  label: string;
  hint?: ReactNode;
  /** The input, textarea or select, with these props on it. */
  children: (control: ControlProps) => ReactNode;
}

export const Field = ({ label, hint, children }: FieldProps) => {
  const id = useId();
  const hintId = `${id}-hint`;
  return (
    <div className={styles.field}>
      <label htmlFor={id} className={styles.label}>
        {label}
      </label>
      <div className={styles.box}>
        {children({
          id,
          className: styles.control,
          'aria-describedby': hint ? hintId : undefined,
        })}
      </div>
      {hint && (
        <div id={hintId} className={styles.hint}>
          {hint}
        </div>
      )}
    </div>
  );
};
