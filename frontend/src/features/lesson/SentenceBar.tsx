import type { Sentence } from '../../api/types';
import { classNames } from '../../utils/classNames';
import styles from './SentenceBar.module.css';

interface SentenceBarProps {
  sentences: Sentence[];
  current: number;
  /** Positions of the sentences that start a paragraph. */
  paragraphs: ReadonlySet<number>;
}

/** The shape of the text. Only a picture: the slider below it says the same. */
export const SentenceBar = ({ sentences, current, paragraphs }: SentenceBarProps) => {
  return (
    <div className={styles.bar} aria-hidden="true" data-testid="sentence-bar">
      {sentences.map((sentence, i) => (
        <span
          key={sentence.index}
          className={classNames(
            styles.sentence,
            paragraphs.has(i) && styles.paragraph,
            i < current && styles.played,
            i === current && styles.current,
            !sentence.audio_url && styles.missing,
          )}
        />
      ))}
    </div>
  );
};
