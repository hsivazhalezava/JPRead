import { Field } from './Field';
import styles from './SearchField.module.css';

interface SearchFieldProps {
  label: string;
  placeholder: string;
  value: string;
  onChange: (value: string) => void;
}

export const SearchField = ({ label, placeholder, value, onChange }: SearchFieldProps) => {
  return (
    <div className={styles.search}>
      <Field label={label}>
        {(control) => (
          <>
            <input
              {...control}
              type="search"
              placeholder={placeholder}
              value={value}
              onChange={(event) => onChange(event.target.value)}
            />
            <svg viewBox="0 0 24 24" aria-hidden="true" className={styles.icon}>
              <circle cx="11" cy="11" r="7" />
              <path d="M20 20l-4-4" />
            </svg>
          </>
        )}
      </Field>
    </div>
  );
};
