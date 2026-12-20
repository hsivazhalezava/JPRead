import type { Exclusion, Settings } from '../../api/types';
import { Card } from '../../components/Card';
import styles from './SettingsPage.module.css';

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
    <Card>
      <fieldset disabled={disabled}>
        <legend className={styles.heading}>Leave out these topics</legend>
        <p className={styles.hint}>
          An AI model reads each text before it becomes a lesson, also texts you paste. It can miss
          some. Tadoku books are not checked.
        </p>
        {options.map((option) => (
          <label key={option} className={styles.check}>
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
            />
            {NAMES[option]}
          </label>
        ))}
      </fieldset>
    </Card>
  );
};
