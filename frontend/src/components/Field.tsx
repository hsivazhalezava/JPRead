import { useId, type ReactNode } from 'react';
import { classNames } from '../utils/classNames';
import styles from './Field.module.css';

interface ControlProps {
  id: string;
  className: string | undefined;
  'aria-describedby': string | undefined;
}

interface FieldProps {
  label: string;
  hint?: ReactNode;
  /** The label is also the heading of its section. */
  heading?: boolean;
  /** Takes the height that is left in a flex column. */
  fill?: boolean;
  /** The input, textarea or select, with these props on it. */
  children: (control: ControlProps) => ReactNode;
}

export const Field = ({ label, hint, heading, fill, children }: FieldProps) => {
  const id = useId();
  const hintId = `${id}-hint`;
  return (
    <div className={classNames(styles.field, fill && styles.fill)}>
      <label htmlFor={id} className={classNames(styles.label, heading && styles.heading)}>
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
