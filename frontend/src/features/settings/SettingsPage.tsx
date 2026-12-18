import { useState } from 'react';
import { put } from '../../api/client';
import type { Settings, SettingsChange } from '../../api/types';
import { LoadState } from '../../components/LoadState';
import { useAction } from '../../hooks/useAction';
import { useGet } from '../../hooks/useGet';
import { formatDateTime } from '../../utils/format';
import { Credits } from './Credits';
import { PlannedSettings } from './PlannedSettings';
import styles from './SettingsPage.module.css';

export const SettingsPage = () => {
  const { data, error, reload, setData } = useGet<Settings>('/settings');
  const { busy, error: saveError, run } = useAction();
  const [saved, setSaved] = useState<string | null>(null);
  if (!data) return <LoadState error={error} onRetry={reload} />;

  const save = (change: SettingsChange, what: string) => {
    setSaved(null);
    void run(async () => {
      setData(await put<Settings>('/settings', change));
      setSaved(`Saved. ${what}`);
    });
  };
  const { voice } = data;

  return (
    <>
      <h1>Settings</h1>
      <p>Changes are saved at once. They apply to lessons and audio made from now on.</p>
      <p role="status" className={styles.status}>
        {busy ? 'Saving...' : saved}
      </p>
      {saveError && <p role="alert">{saveError}</p>}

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

      <section>
        <h2>Voice</h2>
        {voice.available.length > 0 ? (
          <label>
            Voice{' '}
            <select
              value={voice.speaker}
              disabled={busy}
              onChange={(event) => {
                const name = event.target.selectedOptions[0]?.text ?? 'The voice';
                save({ speaker: Number(event.target.value) }, `New audio will use ${name}.`);
              }}
            >
              {voice.credit === null && (
                <option value={voice.speaker}>Style {voice.speaker} (not available)</option>
              )}
              {voice.available.map((v) => (
                <option key={v.speaker} value={v.speaker} lang="ja">
                  {v.character} ({v.style})
                </option>
              ))}
            </select>
          </label>
        ) : (
          <p>The audio service (VOICEVOX) does not answer, so the voice cannot be changed now.</p>
        )}
        {voice.credit && (
          <p>
            Credit: <span lang="ja">{voice.credit}</span>. Check a voice&apos;s terms before
            publishing anything made with it.
          </p>
        )}
      </section>

      <section>
        <h2>AI requests today</h2>
        <table>
          <thead>
            <tr>
              <th scope="col">Model</th>
              <th scope="col">Used for</th>
              <th scope="col">Left today</th>
            </tr>
          </thead>
          <tbody>
            {data.budget.map((b) => (
              <tr key={b.model}>
                <th scope="row">{b.model}</th>
                <td>{b.roles.length > 0 ? b.roles.join(', ') : 'not used in this mode'}</td>
                <td>
                  {b.remaining} of {b.limit}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
        <p>
          Resets at{' '}
          <time dateTime={data.budget_resets_at}>{formatDateTime(data.budget_resets_at)}</time>.
        </p>
        {data.mode === 'dev' && <p>Dev mode: every step uses the cheaper model.</p>}
      </section>

      <PlannedSettings />
      <Credits />
    </>
  );
};
