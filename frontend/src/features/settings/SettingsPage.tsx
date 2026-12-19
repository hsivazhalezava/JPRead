import { useState } from 'react';
import { put } from '../../api/client';
import { apiPaths } from '../../api/paths';
import type { Settings, SettingsChange } from '../../api/types';
import { ErrorText } from '../../components/ErrorText';
import { LoadState } from '../../components/LoadState';
import { useAction } from '../../hooks/useAction';
import { useGet } from '../../hooks/useGet';
import { BudgetSection } from './BudgetSection';
import { Credits } from './Credits';
import { ExclusionSection } from './ExclusionSection';
import { PlannedSettings } from './PlannedSettings';
import styles from './SettingsPage.module.css';
import { VoiceSection } from './VoiceSection';

export const SettingsPage = () => {
  const { data, error, reload, setData } = useGet<Settings>(apiPaths.settings);
  const { busy, error: saveError, run } = useAction();
  const [saved, setSaved] = useState<string | null>(null);
  if (!data) return <LoadState error={error} onRetry={reload} />;

  const save = (change: SettingsChange, what: string) => {
    setSaved(null);
    void run(async () => {
      setData(await put<Settings>(apiPaths.settings, change));
      setSaved(`Saved. ${what}`);
    });
  };

  return (
    <>
      <h1>Settings</h1>
      <p>Changes are saved at once. They apply to lessons and audio made from now on.</p>
      <p role="status" className={styles.status}>
        {busy ? 'Saving...' : saved}
      </p>
      <ErrorText error={saveError} />

      <fieldset disabled={busy}>
        <legend>Level</legend>
        {data.levels.map((level) => (
          <label key={level}>
            <input
              type="radio"
              name="level"
              checked={data.level === level}
              onChange={() => save({ level }, `New lessons will be at ${level}.`)}
            />{' '}
            {level}{' '}
          </label>
        ))}
      </fieldset>

      <VoiceSection
        voice={data.voice}
        disabled={busy}
        onSpeakerChange={(speaker, name) => save({ speaker }, `New audio will use ${name}.`)}
      />
      <ExclusionSection
        settings={data}
        disabled={busy}
        onChange={(exclude) => save({ exclude }, 'It applies to the next story that is picked.')}
      />
      <BudgetSection settings={data} />
      <PlannedSettings />
      <Credits />
    </>
  );
};
