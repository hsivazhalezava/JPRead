import { useEffect, useRef, type ReactNode } from 'react';
import type { LessonStep } from '../../api/types';
import { classNames } from '../../utils/classNames';
import { ProgressError } from './FinishLesson';
import styles from './LessonFrame.module.css';
import type { PlayerLayout } from './PlayerFrame';
import { NextStep, STEP_NAMES, StepNav } from './StepNav';
import type { LessonProgress } from './useLessonProgress';

interface LessonFrameProps {
  steps: readonly LessonStep[];
  progress: LessonProgress;
  header: ReactNode;
  /** Above the player in Listen, where the text is hidden. */
  intro: string;
  player: (layout: PlayerLayout) => ReactNode;
  footer: ReactNode;
  /** The content of the other steps. */
  children: ReactNode;
}

/** The screen of a lesson: header, steps, the open step, and the player under or inside it. */
export const LessonFrame = ({
  steps,
  progress,
  header,
  intro,
  player,
  footer,
  children,
}: LessonFrameProps) => {
  const { step, goTo } = progress;
  const listen = step === 'listen';
  const panel = useRef<HTMLDivElement>(null);
  const openedByNext = useRef<LessonStep | null>(null);
  // The button that was pressed is gone, so the focus moves to the step it opened.
  useEffect(() => {
    if (openedByNext.current !== step) return;
    openedByNext.current = null;
    panel.current?.focus();
  }, [step]);
  const goNext = (next: LessonStep) => {
    openedByNext.current = next;
    goTo(next);
  };
  const end = (
    <>
      <div className={styles.next}>
        <NextStep steps={steps} step={step} onStepChange={goNext} />
      </div>
      {footer}
    </>
  );

  return (
    <article className={styles.frame} onPlayCapture={progress.onPlay}>
      <div className={styles.head}>
        {header}
        <StepNav steps={steps} step={step} onStepChange={goTo} />
      </div>
      {progress.error && (
        <div className={styles.error}>
          <ProgressError error={progress.error} />
        </div>
      )}
      {/* The player is the second child in both layouts, so React keeps it mounted and the audio
          goes on when the step changes. */}
      <section
        aria-label={STEP_NAMES[step]}
        className={classNames(styles.step, listen && styles.listen)}
      >
        {listen ? (
          <p className={styles.intro}>{intro}</p>
        ) : (
          <div key={step} ref={panel} tabIndex={-1} className={styles.panel}>
            <div className={styles.content}>
              {children}
              {end}
            </div>
          </div>
        )}
        {player(listen ? 'large' : 'bar')}
        {listen && <div>{end}</div>}
      </section>
    </article>
  );
};
