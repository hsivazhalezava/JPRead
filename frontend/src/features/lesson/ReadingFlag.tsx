import { useRef } from 'react';
import { CloseIcon } from '../../components/CloseIcon';
import { IconButton } from '../../components/IconButton';
import { classNames } from '../../utils/classNames';
import { CardAnchor } from './CardAnchor';
import { ExclamationIcon } from './PlayerIcons';
import styles from './ReadingFlag.module.css';
import type { OpenCardState } from './useOpenCard';
import cardStyles from './WordCard.module.css';

interface ReadingFlagProps {
  cardKey: string;
  card: OpenCardState;
  /** Its number, from 1. */
  sentence: number;
  /** The sentence ends in a mark such as 。, whose right half is empty. */
  afterGap: boolean;
}

/** After a sentence that the voice may read differently from the furigana. */
export const ReadingFlag = ({ cardKey, card, sentence, afterGap }: ReadingFlagProps) => {
  const button = useRef<HTMLSpanElement>(null);
  const close = () => {
    button.current?.focus(); // the close button is gone
    card.close();
  };
  return (
    <span lang="en">
      <CardAnchor
        cardKey={cardKey}
        card={card}
        button={button}
        breakAfter // the next sentence follows
        label={`Sentence ${sentence}: the voice may differ from the furigana`}
        className={(open) =>
          classNames(styles.flag, afterGap && styles.afterGap, open && styles.open)
        }
        trigger={<ExclamationIcon />}
      >
        <span className={cardStyles.card}>
          <span className={cardStyles.head}>
            <strong className={styles.title}>Voice and furigana may differ</strong>
            {card.pinned && (
              <span className={cardStyles.close}>
                <IconButton quiet label="Close" onClick={close}>
                  <CloseIcon />
                </IconButton>
              </span>
            )}
          </span>
          <span>
            In sentence {sentence}, the voice may read a word differently from the furigana.
          </span>
        </span>
      </CardAnchor>
    </span>
  );
};
