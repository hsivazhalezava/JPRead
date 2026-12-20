import { RUN_SOURCES } from '../../api/types';
import { Button } from '../../components/Button';
import { Field } from '../../components/Field';
import { SearchField } from '../../components/SearchField';
import { sourceLabel } from '../../utils/format';
import { isFiltered, NO_FILTERS, STATUS_NAMES, type Filters } from './filters';
import styles from './LibraryPage.module.css';

interface LibraryFiltersProps {
  filters: Filters;
  levels: string[];
  onChange: (filters: Filters) => void;
}

export const LibraryFilters = ({ filters, levels, onChange }: LibraryFiltersProps) => {
  const set = (change: Partial<Filters>) => onChange({ ...filters, ...change });
  return (
    <search className={styles.filters}>
      <SearchField
        label="Search titles"
        placeholder="Japanese title"
        value={filters.query}
        onChange={(query) => set({ query })}
      />
      <Choice
        label="Source"
        all="All sources"
        options={RUN_SOURCES.map((source) => [source, sourceLabel(source)])}
        value={filters.source}
        onChange={(source) => set({ source })}
      />
      <Choice
        label="Level"
        all="All levels"
        options={levels.map((level) => [level, level])}
        value={filters.level}
        onChange={(level) => set({ level })}
      />
      <Choice
        label="Status"
        all="All"
        options={Object.entries(STATUS_NAMES)}
        value={filters.status}
        onChange={(status) => set({ status })}
      />
      {isFiltered(filters) && (
        <Button variant="link" className={styles.clear} onClick={() => onChange(NO_FILTERS)}>
          Clear
        </Button>
      )}
    </search>
  );
};

interface ChoiceProps {
  label: string;
  all: string;
  options: [value: string, name: string][];
  value: string;
  onChange: (value: string) => void;
}

const Choice = ({ label, all, options, value, onChange }: ChoiceProps) => {
  return (
    <Field label={label}>
      {(control) => (
        <select {...control} value={value} onChange={(event) => onChange(event.target.value)}>
          <option value="">{all}</option>
          {options.map(([option, name]) => (
            <option key={option} value={option}>
              {name}
            </option>
          ))}
        </select>
      )}
    </Field>
  );
};
