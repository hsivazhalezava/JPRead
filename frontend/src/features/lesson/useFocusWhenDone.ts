import { useState } from 'react';
import { focusElement } from '../../utils/focusElement';
import type { LessonProgress } from './useLessonProgress';

/** The Finish button disappears when it is pressed, and the keyboard focus would be lost with it.
 *  Give `targetRef` to the element shown in its place, which then takes the focus. */
export const useFocusWhenDone = ({ done, finish }: Pick<LessonProgress, 'done' | 'finish'>) => {
  const [pressed, setPressed] = useState(false); // stays false if the lesson was done when opened

  return {
    targetRef: done && pressed ? focusElement : undefined,
    finish: () => {
      setPressed(true);
      finish();
    },
  };
};
