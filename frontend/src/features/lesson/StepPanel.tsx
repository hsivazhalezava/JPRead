import { useEffect, useRef, type ReactNode } from 'react';
import type { LessonStep } from '../../api/types';
import styles from './StepPanel.module.css';

/** What LessonFrame gives to every step but Listen. */
export interface StepPanelFrame {
  /** The Next button. Goes after the content. */
  next: ReactNode;
  focusOnOpen: boolean;
  /** Open another step from inside this one, with the focus on it. */
  openStep: (step: LessonStep) => void;
}

interface StepPanelProps {
  frame: StepPanelFrame;
  /** Stays above the content while it scrolls. */
  toolbar?: ReactNode;
  /** Use all the width there is. */
  wide?: boolean;
  /** A column on the right. */
  aside?: ReactNode;
  asideLabel?: string;
  children: ReactNode;
}

/** A step of a lesson: the content that scrolls, with an optional toolbar and side column. */
export const StepPanel = ({
  frame,
  toolbar,
  wide = false,
  aside,
  asideLabel,
  children,
}: StepPanelProps) => {
  const { next, focusOnOpen } = frame;
  const panel = useRef<HTMLDivElement>(null);
  useEffect(() => {
    if (focusOnOpen) panel.current?.focus();
  }, [focusOnOpen]);

  return (
    <div className={styles.step}>
      <div className={styles.main}>
        {toolbar && <div className={styles.toolbar}>{toolbar}</div>}
        <div ref={panel} tabIndex={-1} data-step-panel="" className={styles.panel}>
          <div className={wide ? undefined : styles.content}>
            {children}
            {next}
          </div>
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
