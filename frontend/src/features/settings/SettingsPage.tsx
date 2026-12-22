import { useEffect, useState } from 'react';
import { get, put } from '../../api/client';
import { apiPaths } from '../../api/paths';
import type { Settings, SettingsChange } from '../../api/types';
import { Card } from '../../components/Card';
import { ErrorText } from '../../components/ErrorText';
import { LoadState } from '../../components/LoadState';
import { PageHeader } from '../../components/PageHeader';
import { RadioGroup } from '../../components/RadioGroup';
import { useAction } from '../../hooks/useAction';
import { useGet } from '../../hooks/useGet';
import { euros } from '../../utils/format';
import { BudgetSection } from './BudgetSection';
import { Credits } from './Credits';
import { ExclusionSection } from './ExclusionSection';
import { PlannedSettings } from './PlannedSettings';
import styles from './SettingsPage.module.css';
import { SpendingSection } from './SpendingSection';
import { VoiceSection } from './VoiceSection';

const SAVED_MS = 4000;

export const SettingsPage = () => {
  const { data, error, reload, setData } = useGet<Settings>(apiPaths.settings);
  const { busy, error: saveError, run } = useAction();
  const [saved, setSaved] = useState<string | null>(null);

  useEffect(() => {
    if (!saved) return;
    const timer = window.setTimeout(() => setSaved(null), SAVED_MS);
    return () => window.clearTimeout(timer);
  }, [saved]);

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
      <PageHeader title="Settings" note="Changes apply to lessons and audio made from now on." />
      <div className={styles.messages}>
        <p role="status">{busy ? 'Saving...' : saved}</p>
        <ErrorText error={saveError} />
      </div>
      <div className={styles.columns}>
        <div className={styles.column}>
          <Card>
            <RadioGroup
              legend="Level"
              heading
              options={data.levels.map((level) => ({ value: level, label: level }))}
              value={data.level}
              disabled={busy}
              hint="Lessons are rewritten at about this level."
              onChange={(level) => save({ level }, `New lessons will be at ${level}.`)}
            />
          </Card>
          <VoiceSection
            voice={data.voice}
            disabled={busy}
            onSpeakerChange={(speaker, name) => save({ speaker }, `New audio will use ${name}.`)}
            onCheck={async () => setData(await get<Settings>(apiPaths.settings))}
          />
          <ExclusionSection
            settings={data}
            disabled={busy}
            onChange={(exclude) => save({ exclude }, 'It applies to the next text that is picked.')}
          />
        </div>
        <div className={styles.column}>
          <SpendingSection
            spending={data.spending}
            disabled={busy}
            onLimitChange={(limit) =>
              save({ monthly_eur: limit }, `The monthly limit is ${euros(limit)}.`)
            }
          />
          <BudgetSection settings={data} />
          <PlannedSettings />
        </div>
      </div>
      <Credits />
    </>
  );
};
