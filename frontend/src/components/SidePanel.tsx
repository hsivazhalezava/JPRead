import { useEffect, useId, useRef, type ReactNode } from 'react';
import { Button } from './Button';
import styles from './SidePanel.module.css';

interface SidePanelProps {
  title: string;
  note?: string;
  open: boolean;
  onClose: () => void;
  /** Stays mounted while the panel is closed, so that typed text is not lost. */
  children: ReactNode;
}

/** Over the page, from the right. Escape, the button or a press outside closes it. */
export const SidePanel = ({ title, note, open, onClose, children }: SidePanelProps) => {
  const dialog = useRef<HTMLDialogElement>(null);
  const titleId = useId();

  useEffect(() => {
    const element = dialog.current;
    if (!element || element.open === open) return;
    if (open) element.showModal();
    else element.close();
  }, [open]);

  return (
    <dialog
      ref={dialog}
      aria-labelledby={titleId}
      className={styles.panel}
      onClose={onClose}
      // Not a click: selecting text and letting go outside the panel would close it.
      onPointerDown={(event) => {
        if (event.target === event.currentTarget) onClose();
      }}
    >
      <div className={styles.content}>
        <header className={styles.header}>
          <div>
            <h2 id={titleId}>{title}</h2>
            {note && <p className={styles.note}>{note}</p>}
          </div>
          <Button aria-label="Close" className={styles.close} onClick={onClose}>
            <svg viewBox="0 0 24 24" aria-hidden="true">
              <path d="M6 6l12 12M18 6L6 18" />
            </svg>
          </Button>
        </header>
        <div className={styles.body}>{children}</div>
      </div>
    </dialog>
  );
};
