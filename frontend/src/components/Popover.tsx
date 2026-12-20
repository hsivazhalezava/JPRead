import { useEffect, useId, useRef, useState, type ReactNode } from 'react';
import { Button } from './Button';
import styles from './Popover.module.css';

interface PopoverProps {
  /** Text of the button that opens it. */
  text: string;
  /** Accessible name of the button, if its text needs what is beside it. */
  label?: string;
  /** Changes the look of the button, such as its colour. */
  className?: string;
  /** Mounted only while it is open. */
  children: ReactNode;
}

/** A short explanation under its button. Escape, or a press or focus elsewhere, closes it. */
export const Popover = ({ text, label, className, children }: PopoverProps) => {
  const [open, setOpen] = useState(false);
  const anchor = useRef<HTMLSpanElement>(null);
  const id = useId();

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
        small
        className={className}
        aria-label={label}
        aria-expanded={open}
        aria-controls={open ? id : undefined}
        onClick={() => setOpen(!open)}
      >
        {text}
      </Button>
      {open && (
        <div id={id} className={styles.panel}>
          {children}
        </div>
      )}
    </span>
  );
};
