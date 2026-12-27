import type { ReactNode } from 'react';
import { Button } from '../../components/Button';
import { Card } from '../../components/Card';
import { Notice } from '../../components/Notice';
import { classNames } from '../../utils/classNames';
import { count } from '../../utils/format';
import styles from './MissingAudio.module.css';
import type { MakeAudio } from './useMakeAudio';

interface MissingAudioProps {
  makeAudio: MakeAudio;
  onRead: () => void;
}

/** In Listen in place of the player, for a lesson without any audio. */
export const MissingAudio = ({ makeAudio, onRead }: MissingAudioProps) => {
  const { busy, error, make } = makeAudio;
  if (busy) {
    return (
      <AudioCard title="Making audio" onRead={onRead}>
        <p role="status">
          This can take a few minutes for a long text. You can go to Read meanwhile. The player
          appears here when the audio is ready.
        </p>
      </AudioCard>
    );
  }
  if (error) {
    return (
      <AudioCard title="The audio could not be made" onRead={onRead} onMake={make} failed>
        <div role="alert">
          <p>
            No audio was saved. The lesson text is kept. Check that the voice service is running,
            then try again, or go on with Read.
          </p>
          <Notice>{error}</Notice>
        </div>
      </AudioCard>
    );
  }
  return (
    <AudioCard title="No audio for this lesson" onRead={onRead} onMake={make}>
      <p>
        The voice service was off when this lesson was made, so there is nothing to listen to yet.
        You can make the audio now, or go straight to Read.
      </p>
    </AudioCard>
  );
};

interface AudioCardProps {
  title: string;
  onRead: () => void;
  /** Not while it is being made. */
  onMake?: () => void;
  failed?: boolean;
  children: ReactNode;
}

const AudioCard = ({ title, onRead, onMake, failed = false, children }: AudioCardProps) => {
  return (
    <Card aria-label="Audio" className={classNames(styles.card, failed && styles.failed)}>
      <h2>{title}</h2>
      {children}
      <div className={styles.actions}>
        {onMake && (
          <Button variant="primary" onClick={onMake}>
            {failed ? 'Try again' : 'Make audio'}
          </Button>
        )}
        <Button onClick={onRead}>Go to Read</Button>
      </div>
    </Card>
  );
};

const MOST_NAMED = 5;

/** Sentence 9, sentences 9 and 12, or only how many if there are a lot. */
const nameSentences = (numbers: number[]): string => {
  if (numbers.length === 1) return `Sentence ${numbers.join()} has`;
  if (numbers.length > MOST_NAMED) return `${count(numbers.length, 'sentence')} have`;
  return `Sentences ${new Intl.ListFormat('en-GB').format(numbers.map(String))} have`;
};

interface SkippedSentencesProps {
  makeAudio: MakeAudio;
  /** Numbers of the sentences without audio, from 1. */
  missing: number[];
}

/** Inside the player in Listen, for a lesson where only some sentences have audio. */
export const SkippedSentences = ({ makeAudio, missing }: SkippedSentencesProps) => {
  const { busy, error, make } = makeAudio;
  const one = missing.length === 1;
  return (
    <Notice tone={error ? 'bad' : 'warn'} className={styles.skipped}>
      <div>
        <strong>{nameSentences(missing)} no audio.</strong> The player skips{' '}
        {one ? 'it. It is the striped gap' : 'them. They are the striped gaps'} in the bar.
        {error && <div role="alert">{error}</div>}
      </div>
      <Button busy={busy} onClick={make}>
        {busy ? 'Making audio...' : error ? 'Try again' : 'Make the missing audio'}
      </Button>
    </Notice>
  );
};
