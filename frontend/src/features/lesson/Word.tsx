import { useRef, useState, type FocusEvent, type KeyboardEvent } from 'react';
import type { GlossaryItem, Token } from '../../api/types';
import { RubyText } from '../../components/RubyText';
import { classNames } from '../../utils/classNames';
import { placeCard, type CardPlace } from './placeCard';
import styles from './Word.module.css';
import type { OpenCardState } from './useOpenCard';
import type { SavedWords } from './useSavedWords';
import { WordCard } from './WordCard';

interface WordProps {
  /** Of this word, among all words of the text. */
  cardKey: string;
  card: OpenCardState;
  token: Token;
  glossaryItem: GlossaryItem | undefined;
  savedWords: SavedWords;
}

/**
 * A word in the text. Pointing at it or moving to it with Tab shows its card; a click or Enter
 * keeps the card open.
 */
export const Word = ({ cardKey, card, token, glossaryItem, savedWords }: WordProps) => {
  const button = useRef<HTMLSpanElement>(null);
  const [place, setPlace] = useState<CardPlace>({ above: false, alignRight: false });
  const open = card.openKey === cardKey;

  const updatePlace = () => {
    const panel = button.current?.closest('[data-step-panel]');
    if (!button.current || !panel) return;
    setPlace(placeCard(button.current.getBoundingClientRect(), panel.getBoundingClientRect()));
  };
  const show = () => {
    if (!open) updatePlace();
    card.hover(cardKey, true);
  };
  const toggle = () => {
    if (!open) updatePlace();
    card.toggle(cardKey);
  };
  // The focus goes back to the word before the card, and the button in it, are gone.
  const focusWord = () => button.current?.focus();

  const onFocus = (event: FocusEvent) => {
    // Not after a click: coming back to the browser window would open the card again.
    if (event.target.matches(':focus-visible')) show();
  };
  const onBlur = (event: FocusEvent) => {
    if (!event.currentTarget.contains(event.relatedTarget)) card.hover(cardKey, false);
  };
  const onButtonKeyDown = (event: KeyboardEvent) => {
    if (event.key !== 'Enter' && event.key !== ' ') return;
    event.preventDefault(); // Space would scroll, or start the player
    toggle();
  };

  return (
    <span
      data-word-open={open || undefined}
      className={styles.word}
      onMouseEnter={show}
      onMouseLeave={() => card.hover(cardKey, false)}
      onFocus={onFocus}
      onBlur={onBlur}
      onKeyDown={(event) => {
        if (open && event.key === 'Escape') focusWord(); // useOpenCard closes the card
      }}
    >
      <span
        ref={button}
        role="button"
        tabIndex={0}
        aria-expanded={open}
        className={classNames(styles.text, open && styles.open)}
        onClick={toggle}
        onKeyDown={onButtonKeyDown}
      >
        <RubyText spans={token.ruby} />
      </span>
      {open && (
        <span
          className={classNames(
            styles.place,
            place.above && styles.above,
            place.alignRight && styles.alignRight,
          )}
          lang="en"
          role="status"
        >
          <WordCard
            token={token}
            glossaryItem={glossaryItem}
            savedWords={savedWords}
            onClose={
              card.pinned
                ? () => {
                    focusWord();
                    card.close();
                  }
                : undefined
            }
          />
        </span>
      )}
    </span>
  );
};
