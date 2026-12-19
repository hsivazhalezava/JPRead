import type { Settings } from '../../api/types';
import { Field } from '../../components/Field';

interface VoiceSectionProps {
  voice: Settings['voice'];
  disabled: boolean;
  onSpeakerChange: (speaker: number, name: string) => void;
}

export const VoiceSection = ({ voice, disabled, onSpeakerChange }: VoiceSectionProps) => {
  return (
    <section>
      <h2>Voice</h2>
      {voice.available.length > 0 ? (
        <Field label="Voice">
          {(control) => (
            <select
              {...control}
              value={voice.speaker}
              disabled={disabled}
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
  );
};
