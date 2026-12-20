import { Button } from '../../components/Button';
import { Card } from '../../components/Card';
import { ErrorText } from '../../components/ErrorText';
import { Notice } from '../../components/Notice';
import { classNames } from '../../utils/classNames';
import { count } from '../../utils/format';
import styles from './MissingAudio.module.css';
import type { PlayerLayout } from './PlayerFrame';
import playerStyles from './Player.module.css';
import type { MakeAudio } from './useMakeAudio';

interface MissingAudioProps {
  layout: PlayerLayout;
  makeAudio: MakeAudio;
}

/** In place of the player, for a lesson without any audio. */
export const MissingAudio = ({ layout, makeAudio }: MissingAudioProps) => {
  const { busy, error, make } = makeAudio;
  const large = layout === 'large';
  const Title = large ? 'h2' : 'strong';
  const content = (
    <>
      <Title>{titleOf(makeAudio)}</Title>
      <Explanation busy={busy} error={error} large={large} />
      {!busy && (
        <Button variant="primary" onClick={make}>
          {error ? 'Try again' : 'Generate audio'}
        </Button>
      )}
    </>
  );
  return large ? (
    <Card aria-label="Player">{content}</Card>
  ) : (
    <section aria-label="Player" className={classNames(playerStyles.bar, styles.message)}>
      {content}
    </section>
  );
};

const titleOf = ({ busy, error }: MakeAudio): string => {
  if (busy) return 'Making audio...';
  return error ? 'Audio is still missing' : 'No audio for this lesson';
};

interface ExplanationProps {
  busy: boolean;
  error: string | null;
  large: boolean;
}

const Explanation = ({ busy, error, large }: ExplanationProps) => {
  if (busy) {
    return (
      <p role="status">
        {large
          ? 'This can take a few minutes for a long text. You can go to Read meanwhile. The player appears when the audio is ready.'
          : 'The player appears when it is ready.'}
      </p>
    );
  }
  if (error) return <ErrorText error={error} />;
  return (
    <p>
      The audio service was off when this lesson was made.
      {large && ' You can make the audio now, or skip Listen and go to Read.'}
    </p>
  );
};

const MOST_NAMED = 5;

/** Sentence 9, sentences 9 and 12, or only how many if there are a lot. */
const nameSentences = (numbers: number[]): string => {
  if (numbers.length === 1) return `Sentence ${numbers.join()} has`;
  if (numbers.length > MOST_NAMED) return `${count(numbers.length, 'sentence')} have`;
  return `Sentences ${new Intl.ListFormat('en-GB').format(numbers.map(String))} have`;
};

interface SkippedSentencesProps extends MissingAudioProps {
  /** Numbers of the sentences without audio, from 1. */
  missing: number[];
  current: number;
}

/** Inside the player, for a lesson where only some sentences have audio. */
export const SkippedSentences = ({
  layout,
  makeAudio,
  missing,
  current,
}: SkippedSentencesProps) => {
  const { busy, error, make } = makeAudio;
  const large = layout === 'large';
  const isSkipped = missing.includes(current);
  return (
    <Notice tone={error ? 'bad' : 'warn'} className={styles.skipped}>
      <div>
        <strong>{nameSentences(missing)} no audio.</strong>
        {large && ' The player skips them. They are hatched in the bar above.'}
        {isSkipped && missing.length > 1 && <div>Sentence {current} has no audio.</div>}
        {error && <div role="alert">{error}</div>}
      </div>
      <Button busy={busy} onClick={make}>
        {busy ? 'Making audio...' : error ? 'Try again' : 'Generate missing audio'}
      </Button>
    </Notice>
  );
};
