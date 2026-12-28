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
  cardId: string;
  openCard: OpenCardState;
  sentenceNumber: number;
  /** The right half of a mark such as 。 is empty, so the flag moves closer to it. */
  afterPunctuation: boolean;
}

/** Exclamation mark after a sentence that the voice may read differently from the furigana. */
export const ReadingFlag = ({
  cardId,
  openCard,
  sentenceNumber,
  afterPunctuation,
}: ReadingFlagProps) => {
  const triggerRef = useRef<HTMLSpanElement>(null);
  const close = () => {
    triggerRef.current?.focus(); // the close button unmounts with the card
    openCard.close();
  };
  return (
    <span lang="en">
      <CardAnchor
        cardId={cardId}
        openCard={openCard}
        triggerRef={triggerRef}
        canLineBreak // a new sentence can always start a line
        triggerAriaLabel={`Sentence ${sentenceNumber}: the voice may differ from the furigana`}
        getTriggerClassName={(isOpen) =>
          classNames(styles.flag, afterPunctuation && styles.afterGap, isOpen && styles.open)
        }
        triggerContent={<ExclamationIcon />}
      >
        <span className={cardStyles.card}>
          <span className={cardStyles.head}>
            <strong className={styles.title}>Voice and furigana may differ</strong>
            {openCard.pinned && (
              <span className={cardStyles.close}>
                <IconButton variant="quiet" size="small" label="Close" onClick={close}>
                  <CloseIcon />
                </IconButton>
              </span>
            )}
          </span>
          <span>
            In sentence {sentenceNumber}, the voice may read a word differently from the furigana.
          </span>
        </span>
      </CardAnchor>
    </span>
  );
};
