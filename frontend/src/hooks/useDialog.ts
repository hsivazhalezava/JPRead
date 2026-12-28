import { useEffect, useRef, type PointerEvent, type RefObject } from 'react';

/**
 * Props for a modal <dialog>. Escape or a press outside closes it. Its content has to cover it, so
 * that a press on the dialog itself is one on the backdrop.
 *
 * @param initialFocus - What gets the focus when it opens. By default the first button or field.
 */
export const useDialog = (
  open: boolean,
  onClose: () => void,
  initialFocus?: RefObject<HTMLElement | null>,
) => {
  const ref = useRef<HTMLDialogElement>(null);

  useEffect(() => {
    const element = ref.current;
    if (!element || element.open === open) return;
    if (open) {
      element.showModal();
      initialFocus?.current?.focus();
    } else {
      element.close();
    }
  }, [open, initialFocus]);

  return {
    ref,
    onClose,
    // Not a click: selecting text and letting go outside would close it.
    onPointerDown: (event: PointerEvent<HTMLDialogElement>) => {
      if (event.target === event.currentTarget) onClose();
    },
  };
};
