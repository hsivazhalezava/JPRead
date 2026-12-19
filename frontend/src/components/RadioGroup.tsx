import { useId, type ReactNode } from 'react';
import styles from './RadioGroup.module.css';

interface RadioGroupProps<T extends string> {
  legend: string;
  options: readonly { value: T; label: string }[];
  value: T | null;
  disabled?: boolean;
  onChange: (value: T) => void;
  /** Below the options, such as a note about them. */
  children?: ReactNode;
}

export const RadioGroup = <T extends string>({
  legend,
  options,
  value,
  disabled = false,
  onChange,
  children,
}: RadioGroupProps<T>) => {
  const name = useId();
  return (
    <fieldset disabled={disabled}>
      <legend>{legend}</legend>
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
