import {
  useState,
  type FocusEvent,
  type KeyboardEvent,
  type ReactNode,
  type RefObject,
} from 'react';
import { classNames } from '../../utils/classNames';
import styles from './CardAnchor.module.css';
import { cardSize, placeCard, type CardPlace } from './placeCard';
import type { OpenCardState } from './useOpenCard';

interface CardAnchorProps {
  /** Of this card, among all cards of the text. */
  cardKey: string;
  card: OpenCardState;
  /** Accessible name, if the trigger has no text that says it. */
  label?: string;
  /** Look of the trigger. */
  className: (open: boolean) => string | undefined;
  /** What is pointed at. */
  trigger: ReactNode;
  /** The trigger, so that a card with a close button can give the focus back. */
  button: RefObject<HTMLSpanElement | null>;
  /** A line can break between this and what follows. */
  breakAfter: boolean;
  /** The card. */
  children: ReactNode;
}

/**
 * Something in the text that has a card. Pointing at it or moving to it with Tab shows the card; a
 * click or Enter keeps it open.
 */
export const CardAnchor = ({
  cardKey,
  card,
  label,
  className,
  trigger,
  button,
  breakAfter,
  children,
}: CardAnchorProps) => {
  const [place, setPlace] = useState<CardPlace>({ above: false, alignRight: false });
  const open = card.openKey === cardKey;

  // Before the card is there: drawn at the wrong side first, it can move the text under the
  // pointer, and then it closes and opens without end.
  const updatePlace = () => {
    const panel = button.current?.closest('[data-step-panel]');
    if (!button.current || !panel) return;
    const word = button.current.getBoundingClientRect();
    setPlace(placeCard(word, panel.getBoundingClientRect(), cardSize()));
  };
  const show = () => {
    if (!open) updatePlace();
    card.hover(cardKey, true);
  };
  const toggle = () => {
    if (!open) updatePlace();
    card.toggle(cardKey);
  };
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
    <>
      <span
        data-word-open={open || undefined}
        className={styles.word}
        onMouseEnter={show}
        onMouseLeave={() => card.hover(cardKey, false)}
        onFocus={onFocus}
        onBlur={onBlur}
        onKeyDown={(event) => {
          // The focus may be in the card, which useOpenCard closes.
          if (open && event.key === 'Escape') button.current?.focus();
        }}
      >
        <span
          ref={button}
          role="button"
          tabIndex={0}
          aria-expanded={open}
          aria-label={label}
          className={className(open)}
          onClick={toggle}
          onKeyDown={onButtonKeyDown}
        >
          {trigger}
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
            {children}
          </span>
        )}
      </span>
      {open && breakAfter && <span className={styles.lineBreak} />}
    </>
  );
};
