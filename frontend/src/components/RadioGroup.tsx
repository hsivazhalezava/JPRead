import { useId, type ReactNode } from 'react';
import { classNames } from '../utils/classNames';
import styles from './RadioGroup.module.css';

interface RadioGroupProps<T extends string> {
  legend: string;
  /** The legend is also the heading of its section. */
  heading?: boolean;
  options: readonly { value: T; label: string }[];
  value: T | null;
  disabled?: boolean;
  hint?: string;
  onChange: (value: T) => void;
  /** Below the options, such as a note about them. */
  children?: ReactNode;
}

export const RadioGroup = <T extends string>({
  legend,
  heading,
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
      <legend className={classNames(heading && styles.heading)}>{legend}</legend>
      {hint && <p className={styles.hint}>{hint}</p>}
      <div className={styles.options}>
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
