import { useEffect, useRef } from 'react';
import type { LessonProgress } from './useLessonProgress';

/** The Finish button disappears when it is pressed, and the keyboard focus would be lost with it.
 *  This moves the focus to `target`, the element shown in its place. */
export const useFocusWhenDone = <T extends HTMLElement>({
  done,
  finish,
}: Pick<LessonProgress, 'done' | 'finish'>) => {
  const target = useRef<T>(null);
  const pressed = useRef(false); // stays false if the lesson was already done when it was opened
  useEffect(() => {
    if (done && pressed.current) target.current?.focus();
  }, [done]);

  return {
    target,
    finish: () => {
      pressed.current = true;
      finish();
    },
  };
};
