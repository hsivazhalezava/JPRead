import { useId, type ReactNode } from 'react';
import { classNames } from '../utils/classNames';
import styles from './RadioGroup.module.css';

interface RadioGroupProps<T extends string> {
  legend: string;
  /** Adds "Optional" after the legend. */
  isOptional?: boolean;
  /** Stretches the options to equal widths across the row. */
  fill?: boolean;
  options: readonly { value: T; label: string }[];
  value: T | null;
  disabled?: boolean;
  hint?: string;
  onChange: (value: T) => void;
  children?: ReactNode;
}

export const RadioGroup = <T extends string>({
  legend,
  isOptional = false,
  fill = false,
  options,
  value,
  disabled = false,
  hint,
  onChange,
  children,
}: RadioGroupProps<T>) => {
  const name = useId();
  return (
    <fieldset disabled={disabled}>
      <legend className={styles.heading}>
        {legend}
        {isOptional && <span className={styles.optional}> Optional</span>}
      </legend>
      {hint && <p className={styles.hint}>{hint}</p>}
      <div className={classNames(styles.options, fill && styles.fill)}>
        {options.map((option) => (
          <label key={option.value} className={styles.option}>
            <input
              type="radio"
              name={name}
              checked={option.value === value}
              onChange={() => onChange(option.value)}
            />
            {option.label}
          </label>
        ))}
      </div>
      {children}
    </fieldset>
  );
};
