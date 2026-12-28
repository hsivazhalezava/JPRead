import { useEffect, useRef, type ReactNode } from 'react';
import styles from './StepPanel.module.css';

/** Passed by LessonFrame to every step except Listen. */
export interface StepPanelFrame {
  /** The Next button, shown after the content. */
  next: ReactNode;
  /** The credits, shown last. */
  footer: ReactNode;
  focusOnOpen: boolean;
}

interface StepPanelProps {
  frame: StepPanelFrame;
  /** Stays in place while the content scrolls. */
  toolbar?: ReactNode;
  /** Column on the right. */
  aside?: ReactNode;
  asideLabel?: string;
  children: ReactNode;
}

export const StepPanel = ({ frame, toolbar, aside, asideLabel, children }: StepPanelProps) => {
  const { next, footer, focusOnOpen } = frame;
  const panel = useRef<HTMLDivElement>(null);
  useEffect(() => {
    if (focusOnOpen) panel.current?.focus();
  }, [focusOnOpen]);

  return (
    <div className={styles.step}>
      <div className={styles.main}>
        {toolbar && <div className={styles.toolbar}>{toolbar}</div>}
        <div ref={panel} tabIndex={-1} data-step-panel="" className={styles.panel}>
          {children}
          {next}
          {footer}
        </div>
      </div>
      {aside && (
        <aside aria-label={asideLabel} className={styles.aside}>
          {aside}
        </aside>
      )}
    </div>
  );
};
