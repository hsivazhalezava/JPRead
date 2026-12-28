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
  labelAsHeading?: boolean;
  labelHidden?: boolean;
  /** Grows to fill the height left in a flex column. */
  fillHeight?: boolean;
  children: (control: ControlProps) => ReactNode;
}

export const Field = ({
  label,
  hint,
  labelAsHeading,
  labelHidden,
  fillHeight,
  children,
}: FieldProps) => {
  const id = useId();
  const hintId = `${id}-hint`;
  return (
    <div className={classNames(styles.field, fillHeight && styles.fill)}>
      <label
        htmlFor={id}
        className={classNames(
          styles.label,
          labelAsHeading && styles.heading,
          labelHidden && styles.labelHidden,
        )}
      >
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
