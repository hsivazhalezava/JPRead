import { useEffect, useId, useRef, useState, type ReactNode } from 'react';
import { Button } from './Button';
import { CloseIcon } from './CloseIcon';
import { IconButton } from './IconButton';
import styles from './Popover.module.css';

interface PopoverProps {
  text: string;
  /** Accessible name of the button, if its text alone is unclear, such as "Why?". */
  label?: string;
  buttonClassName?: string;
  /** Mounted only while the popover is open. */
  children: ReactNode;
}

/** A short explanation that opens under its button. Escape, the close button, or a click or focus
 *  outside closes it. */
export const Popover = ({ text, label, buttonClassName, children }: PopoverProps) => {
  const [open, setOpen] = useState(false);
  const anchor = useRef<HTMLSpanElement>(null);
  const button = useRef<HTMLButtonElement>(null);
  const id = useId();
  const close = () => {
    setOpen(false);
    button.current?.focus();
  };

  useEffect(() => {
    if (!open) return;
    const onKeyDown = (event: KeyboardEvent) => {
      if (event.key === 'Escape') setOpen(false);
    };
    const onElsewhere = (event: Event) => {
      if (event.target instanceof Node && !anchor.current?.contains(event.target)) setOpen(false);
    };
    window.addEventListener('keydown', onKeyDown);
    window.addEventListener('pointerdown', onElsewhere);
    window.addEventListener('focusin', onElsewhere);
    return () => {
      window.removeEventListener('keydown', onKeyDown);
      window.removeEventListener('pointerdown', onElsewhere);
      window.removeEventListener('focusin', onElsewhere);
    };
  }, [open]);

  return (
    <span ref={anchor} className={styles.anchor}>
      <Button
        ref={button}
        small
        className={buttonClassName}
        aria-label={label}
        aria-expanded={open}
        aria-controls={open ? id : undefined}
        onClick={() => setOpen(!open)}
      >
        {text}
      </Button>
      {open && (
        <div id={id} className={styles.panel}>
          <div className={styles.close}>
            <IconButton label="Close" borderless onClick={close}>
              <CloseIcon />
            </IconButton>
          </div>
          {children}
        </div>
      )}
    </span>
  );
};
