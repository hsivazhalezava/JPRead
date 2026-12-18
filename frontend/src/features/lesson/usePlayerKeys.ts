import { useEffect, useRef } from 'react';

export const SPEEDS = [0.75, 1, 1.25];

const TYPING = 'textarea, select, input:not([type=checkbox], [type=range])';
const USES_SPACE = 'button, summary, [role=button], input[type=checkbox]';

const within = (target: EventTarget | null, selector: string): boolean => {
  return target instanceof Element && target.closest(selector) !== null;
};

export interface PlayerActions {
  toggle: () => void;
  back: () => void;
  forward: () => void;
  slower: () => void;
  faster: () => void;
}

/** Space, the arrows, - and + anywhere on the page, except where the learner types. */
export const usePlayerKeys = (actions: PlayerActions): void => {
  // A clicked button keeps the focus, but Space should still play. Only for someone who moves
  // through the page with Tab does Space belong to the focused button.
  const tabbing = useRef(false);
  useEffect(() => {
    const onPointerDown = () => {
      tabbing.current = false;
    };
    window.addEventListener('pointerdown', onPointerDown, true);
    return () => window.removeEventListener('pointerdown', onPointerDown, true);
  }, []);

  useEffect(() => {
    const onKeyDown = (event: KeyboardEvent) => {
      if (event.key === 'Tab') tabbing.current = true;
      if (event.ctrlKey || event.metaKey || event.altKey) return;
      if (within(event.target, TYPING)) return;
      switch (event.key) {
        case ' ':
          if (tabbing.current && within(event.target, USES_SPACE)) return;
          actions.toggle();
          break;
        case 'ArrowLeft':
          actions.back();
          break;
        case 'ArrowRight':
          actions.forward();
          break;
        case '-':
          actions.slower();
          break;
        case '+':
        case '=':
          actions.faster();
          break;
        default:
          return;
      }
      event.preventDefault();
      event.stopPropagation();
    };
    // Capture: before the focused word or the position slider handles the key itself.
    window.addEventListener('keydown', onKeyDown, true);
    return () => window.removeEventListener('keydown', onKeyDown, true);
  }, [actions]);
};
