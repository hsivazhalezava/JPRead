import { useEffect, useEffectEvent } from 'react';

/**
 * Listens on the whole page. For keys that work wherever the focus is, and presses outside an
 * element: a handler on a component gets only the events inside it.
 *
 * @param capture - Handle the event before the element it happened on does.
 */
export const useWindowEvent = <K extends keyof WindowEventMap>(
  type: K,
  handler: (event: WindowEventMap[K]) => void,
  capture = false,
): void => {
  const onEvent = useEffectEvent(handler);
  useEffect(() => {
    window.addEventListener(type, onEvent, capture);
    return () => window.removeEventListener(type, onEvent, capture);
  }, [type, capture]);
};
