import {
  useRef,
  useState,
  type FocusEvent,
  type KeyboardEvent,
  type ReactNode,
  type RefObject,
} from 'react';
import { createPortal } from 'react-dom';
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
  /** Content of the card. */
  children: ReactNode;
}

/** A word or icon in the text that opens a card. Hovering it or moving to it with Tab shows the
 *  card. A click or Enter keeps it open.
 *
 *  The card is at the end of the panel, not in the text: there it could change where the lines
 *  break. React still treats it as a child of the word, so hover and focus work for both. */
export const CardAnchor = ({
  cardId,
  openCard,
  triggerAriaLabel,
  getTriggerClassName,
  triggerContent,
  triggerRef,
  children,
}: CardAnchorProps) => {
  const [placement, setPlacement] = useState<CardPlacement>({ above: false, alignRight: false });
  const [panel, setPanel] = useState<Element | null>(null);
  const cardRef = useRef<HTMLSpanElement>(null);
  const isOpen = openCard.id === cardId;

  // Called before the card opens, so that it does not jump from one side to the other.
  const updatePlacement = () => {
    const panel = triggerRef.current?.closest('[data-step-panel]');
    if (!triggerRef.current || !panel) return;
    setPanel(panel);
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
    const inside = [event.currentTarget, cardRef.current].some((element) =>
      element?.contains(event.relatedTarget),
    );
    if (!inside) openCard.hover(cardId, false);
  };
  // Tab goes from the word to the buttons of its card, and then to the next word.
  const onTab = (event: KeyboardEvent) => {
    const buttons = cardRef.current?.querySelectorAll<HTMLElement>('button:enabled') ?? [];
    const stops = [triggerRef.current, ...buttons];
    const from = stops.findIndex((stop) => stop === event.target);
    const next = stops[from + (event.shiftKey ? -1 : 1)];
    if (next) {
      event.preventDefault();
      next.focus();
    } else if (!event.shiftKey) {
      triggerRef.current?.focus(); // the browser goes on from here
    }
  };
  const onKeyDown = (event: KeyboardEvent) => {
    if (!isOpen) return;
    if (event.key === 'Tab') onTab(event);
    // useOpenCard closes the card on Escape. The focus may be inside it and would be lost.
    if (event.key === 'Escape') triggerRef.current?.focus();
  };
  const onTriggerKeyDown = (event: KeyboardEvent) => {
    if (event.key !== 'Enter' && event.key !== ' ') return;
    event.preventDefault(); // Space would scroll, or start the player
    toggle();
  };

  return (
    <span
      data-card-open={isOpen || undefined}
      className={styles.anchor}
      onMouseEnter={show}
      onMouseLeave={() => openCard.hover(cardId, false)}
      onFocus={onFocus}
      onBlur={onBlur}
      onKeyDown={onKeyDown}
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
      {isOpen &&
        panel &&
        createPortal(
          <span
            ref={cardRef}
            data-card-open
            className={classNames(
              styles.card,
              placement.above && styles.above,
              placement.alignRight && styles.alignRight,
            )}
            lang="en"
            role="status"
          >
            {children}
          </span>,
          panel,
        )}
    </span>
  );
};
