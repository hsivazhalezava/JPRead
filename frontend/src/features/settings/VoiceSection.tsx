import { useState } from 'react';
import type { Settings } from '../../api/types';
import { Button } from '../../components/Button';
import { Card } from '../../components/Card';
import { ErrorText } from '../../components/ErrorText';
import { Field } from '../../components/Field';
import { Notice } from '../../components/Notice';
import { useAction } from '../../hooks/useAction';

interface VoiceSectionProps {
  voice: Settings['voice'];
  disabled: boolean;
  onSpeakerChange: (speaker: number, name: string) => void;
  /** Loads the settings again, to see if the voice service is running. */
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
        labelAsHeading
        hint={!serviceOff && 'Used for new audio. The player names the voice of each lesson.'}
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
            <strong>The voice service is not answering</strong>, so the list of voices could not be
            loaded. Your chosen voice is kept. New lessons are made without audio until it runs.
            Start VOICEVOX, then press Check again.
          </p>
          <Button busy={busy} onClick={check}>
            Check again
          </Button>
          <p role="status">{busy ? 'Checking...' : checked && 'Still no answer.'}</p>
          <ErrorText error={error} />
        </Notice>
      )}
      {voice.credit && (
        <p>
          Credit: <span lang="ja">{voice.credit}</span>.
        </p>
      )}
    </Card>
  );
};
