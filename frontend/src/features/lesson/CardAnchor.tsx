import {
  useState,
  type FocusEvent,
  type KeyboardEvent,
  type ReactNode,
  type RefObject,
} from 'react';
import { classNames } from '../../utils/classNames';
import styles from './CardAnchor.module.css';
import { cardSize, placeCard, type CardPlacement } from './placeCard';
import type { OpenCardState } from './useOpenCard';

interface CardAnchorProps {
  /** Unique among all cards of the text. */
  cardId: string;
  openCard: OpenCardState;
  /** Accessible name, for a trigger without text. */
  triggerAriaLabel?: string;
  getTriggerClassName: (isOpen: boolean) => string | undefined;
  triggerContent: ReactNode;
  /** The close button of a card uses it to return the focus. */
  triggerRef: RefObject<HTMLSpanElement | null>;
  canLineBreak: boolean;
  /** Content of the card. */
  children: ReactNode;
}

/** A word or icon in the text that opens a card. Hovering it or moving to it with Tab shows the
 *  card. A click or Enter keeps it open. */
export const CardAnchor = ({
  cardId,
  openCard,
  triggerAriaLabel,
  getTriggerClassName,
  triggerContent,
  triggerRef,
  canLineBreak,
  children,
}: CardAnchorProps) => {
  const [placement, setPlacement] = useState<CardPlacement>({ above: false, alignRight: false });
  const isOpen = openCard.id === cardId;

  // Called before the card opens. A card that opens on the wrong side can move the text under the
  // pointer, and would then close and open in a loop.
  const updatePlacement = () => {
    const panel = triggerRef.current?.closest('[data-step-panel]');
    if (!triggerRef.current || !panel) return;
    const triggerBox = triggerRef.current.getBoundingClientRect();
    setPlacement(placeCard(triggerBox, panel.getBoundingClientRect(), cardSize()));
  };
  const show = () => {
    if (!isOpen) updatePlacement();
    openCard.hover(cardId, true);
  };
  const toggle = () => {
    if (!isOpen) updatePlacement();
    openCard.toggle(cardId);
  };
  const onFocus = (event: FocusEvent) => {
    // Only for keyboard focus. After a click, returning to the browser window focuses the word
    // again, and that would reopen its card.
    if (event.target.matches(':focus-visible')) show();
  };
  const onBlur = (event: FocusEvent) => {
    if (!event.currentTarget.contains(event.relatedTarget)) openCard.hover(cardId, false);
  };
  const onTriggerKeyDown = (event: KeyboardEvent) => {
    if (event.key !== 'Enter' && event.key !== ' ') return;
    event.preventDefault(); // Space would scroll, or start the player
    toggle();
  };

  return (
    <>
      <span
        data-card-open={isOpen || undefined}
        className={styles.anchor}
        onMouseEnter={show}
        onMouseLeave={() => openCard.hover(cardId, false)}
        onFocus={onFocus}
        onBlur={onBlur}
        onKeyDown={(event) => {
          // useOpenCard closes the card on Escape. The focus may be inside it and would be lost.
          if (isOpen && event.key === 'Escape') triggerRef.current?.focus();
        }}
      >
        <span
          ref={triggerRef}
          role="button"
          tabIndex={0}
          aria-expanded={isOpen}
          aria-label={triggerAriaLabel}
          className={getTriggerClassName(isOpen)}
          onClick={toggle}
          onKeyDown={onTriggerKeyDown}
        >
          {triggerContent}
        </span>
        {isOpen && (
          <span
            className={classNames(
              styles.card,
              placement.above && styles.above,
              placement.alignRight && styles.alignRight,
            )}
            lang="en"
            role="status"
          >
            {children}
          </span>
        )}
      </span>
      {isOpen && canLineBreak && <span className={styles.lineBreak} />}
    </>
  );
};
