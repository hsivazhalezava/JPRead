import { useState } from 'react';
import type { Settings } from '../../api/types';
import { Button } from '../../components/Button';
import { Card } from '../../components/Card';
import { ErrorText } from '../../components/ErrorText';
import { Field } from '../../components/Field';
import { Notice } from '../../components/Notice';
import { useAction } from '../../hooks/useAction';
import styles from './SettingsPage.module.css';

interface VoiceSectionProps {
  voice: Settings['voice'];
  disabled: boolean;
  onSpeakerChange: (speaker: number, name: string) => void;
  /** Fetch the settings again. */
  onCheck: () => Promise<void>;
}

export const VoiceSection = ({ voice, disabled, onSpeakerChange, onCheck }: VoiceSectionProps) => {
  const serviceOff = voice.available.length === 0;
  const { busy, error, run } = useAction();
  const [checked, setChecked] = useState(false);
  const check = () =>
    void run(async () => {
      setChecked(false);
      await onCheck();
      setChecked(true);
    });
  return (
    <Card>
      <Field
        label="Voice"
        heading
        hint="Used for new audio. The player names the voice of each lesson."
      >
        {(control) => (
          <select
            {...control}
            value={voice.speaker}
            disabled={disabled || serviceOff}
            onChange={(event) => {
              const name = event.target.selectedOptions[0]?.text ?? 'The voice';
              onSpeakerChange(Number(event.target.value), name);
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
        )}
      </Field>
      {serviceOff && (
        <Notice tone="warn">
          <p>
            <strong>The audio service (VOICEVOX) does not answer</strong>, so the voices cannot be
            listed and the voice cannot be changed. Start it, then check again.
          </p>
          <Button busy={busy} onClick={check}>
            Check again
          </Button>
          <p role="status">{busy ? 'Checking...' : checked && 'Still no answer.'}</p>
          <ErrorText error={error} />
        </Notice>
      )}
      {voice.credit && (
        <p className={styles.hint}>
          Credit: <span lang="ja">{voice.credit}</span>. Check a voice&apos;s terms before
          publishing anything made with it.
        </p>
      )}
    </Card>
  );
};
