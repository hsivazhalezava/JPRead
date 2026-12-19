import type { Exclusion, Settings } from '../../api/types';

const NAMES: Record<Exclusion, string> = {
  sexual_content: 'Sexual content',
  graphic_self_harm: 'Graphic self-harm',
};

interface ExclusionSectionProps {
  settings: Pick<Settings, 'exclude' | 'exclude_options'>;
  disabled: boolean;
  onChange: (exclude: Exclusion[]) => void;
}

export const ExclusionSection = ({ settings, disabled, onChange }: ExclusionSectionProps) => {
  const { exclude, exclude_options: options } = settings;
  return (
    <fieldset disabled={disabled}>
      <legend>Leave out of SCP stories</legend>
      <p>Many of them are horror. An AI model checks each story for this, so it can miss some.</p>
      {options.map((option) => (
        <div key={option}>
          <label>
            <input
              type="checkbox"
              checked={exclude.includes(option)}
              onChange={(event) =>
                onChange(
                  options.filter((o) =>
                    o === option ? event.target.checked : exclude.includes(o),
                  ),
                )
              }
            />{' '}
            {NAMES[option]}
          </label>
        </div>
      ))}
    </fieldset>
  );
};
