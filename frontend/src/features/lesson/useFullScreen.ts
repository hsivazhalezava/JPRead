import { useEffect, useState, type RefObject } from 'react';

interface FullScreen {
  on: boolean;
  /** Null if the browser does not allow it. */
  toggle: (() => void) | null;
}

/** Shows one element on the whole screen. Escape leaves it too, which the browser handles. */
export const useFullScreen = (element: RefObject<HTMLElement | null>): FullScreen => {
  const [on, setOn] = useState(false);
  useEffect(() => {
    const onChange = () =>
      setOn(element.current !== null && document.fullscreenElement === element.current);
    document.addEventListener('fullscreenchange', onChange);
    return () => document.removeEventListener('fullscreenchange', onChange);
  }, [element]);

  const toggle = () => {
    const change = on ? document.exitFullscreen() : element.current?.requestFullscreen();
    change?.catch(() => undefined); // refused: everything stays as it was
  };
  return { on, toggle: document.fullscreenEnabled ? toggle : null };
};
