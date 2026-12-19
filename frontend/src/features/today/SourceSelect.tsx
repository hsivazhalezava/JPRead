import { RUN_SOURCES, type RunSource } from '../../api/types';
import { Field } from '../../components/Field';
import { sourceLabel } from '../../utils/format';

interface SourceSelectProps {
  source: RunSource;
  disabled: boolean;
  onSourceChange: (source: RunSource) => void;
}

export const SourceSelect = ({ source, disabled, onSourceChange }: SourceSelectProps) => {
  return (
    <Field label="Source of a new lesson">
      {(control) => (
        <select
          {...control}
          value={source}
          disabled={disabled}
          onChange={(event) => {
            const chosen = RUN_SOURCES.find((s) => s === event.target.value);
            if (chosen) onSourceChange(chosen);
          }}
        >
          {RUN_SOURCES.map((s) => (
            <option key={s} value={s}>
              {sourceLabel(s)}
            </option>
          ))}
        </select>
      )}
    </Field>
  );
};
