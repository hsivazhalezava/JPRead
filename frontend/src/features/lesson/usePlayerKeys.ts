import { useRef } from 'react';
import { useWindowEvent } from '../../hooks/useWindowEvent';

export const SPEEDS = [0.75, 1, 1.25];

const TYPING = 'textarea, select, input:not([type=checkbox], [type=range])';
const USES_SPACE = 'button, summary, [role=button], input[type=checkbox]';

const within = (target: EventTarget | null, selector: string): boolean => {
  return target instanceof Element && target.closest(selector) !== null;
};

/** While a book has the focus, Left and Right turn or scroll its pages. */
const belongsToBook = ({ key, target }: KeyboardEvent): boolean => {
  return (key === 'ArrowLeft' || key === 'ArrowRight') && within(target, '[data-own-arrows]');
};

export interface PlayerActions {
  toggle: () => void;
  back: () => void;
  forward: () => void;
  slower: () => void;
  faster: () => void;
}

const KEY_ACTIONS: Record<string, keyof PlayerActions> = {
  ' ': 'toggle',
  ArrowLeft: 'back',
  ArrowRight: 'forward',
  '-': 'slower',
  '+': 'faster',
  '=': 'faster',
};

/** The player is behind it then, and the keys are for the dialog. */
const isDialogOpen = (): boolean => document.querySelector('dialog[open]') !== null;

const isShortcut = (event: KeyboardEvent): boolean => {
  return event.ctrlKey || event.metaKey || event.altKey;
};

/** Space, the arrows, - and + anywhere on the page, except where the learner types and while
 *  a dialog is open. The arrows also not in a book. */
export const usePlayerKeys = (actions: PlayerActions): void => {
  // A clicked button keeps the focus, but Space should still play. Only for someone who moves
  // through the page with Tab does Space belong to the focused button.
  const tabbing = useRef(false);
  const belongsToButton = ({ key, target }: KeyboardEvent) =>
    key === ' ' && tabbing.current && within(target, USES_SPACE);

  const onPointerDown = () => {
    tabbing.current = false;
  };
  const onKeyDown = (event: KeyboardEvent) => {
    if (event.key === 'Tab') tabbing.current = true;
    const action = KEY_ACTIONS[event.key];
    if (!action || isShortcut(event) || within(event.target, TYPING)) return;
    if (isDialogOpen() || belongsToButton(event) || belongsToBook(event)) return;
    actions[action]();
    event.preventDefault();
    event.stopPropagation();
  };

  // Capture: before the focused word or the position slider handles the key itself.
  useWindowEvent('pointerdown', onPointerDown, true);
  useWindowEvent('keydown', onKeyDown, true);
};
