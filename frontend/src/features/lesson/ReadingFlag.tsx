import { useRef } from 'react';
import { CardAnchor } from './CardAnchor';
import styles from './ReadingFlag.module.css';
import type { OpenCardState } from './useOpenCard';
import cardStyles from './WordCard.module.css';

interface ReadingFlagProps {
  cardKey: string;
  card: OpenCardState;
}

/** After a sentence that the voice may read differently from the furigana. */
export const ReadingFlag = ({ cardKey, card }: ReadingFlagProps) => {
  const button = useRef<HTMLSpanElement>(null);
  return (
    <span lang="en">
      <CardAnchor
        cardKey={cardKey}
        card={card}
        button={button}
        breakAfter // the next sentence follows
        label="Check reading"
        className={() => styles.flag}
        trigger="!"
      >
        <span className={cardStyles.card}>
          <strong>Check reading</strong>
          <span>
            The voice may read a word in this sentence differently from the furigana. Either can be
            wrong.
          </span>
        </span>
      </CardAnchor>
    </span>
  );
};
