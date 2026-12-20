import { Fragment, useState, type ReactNode } from 'react';
import type { LessonStep } from '../../api/types';
import { classNames } from '../../utils/classNames';
import { ProgressError } from './FinishLesson';
import styles from './LessonFrame.module.css';
import type { PlayerLayout } from './PlayerFrame';
import type { StepPanelFrame } from './StepPanel';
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
  /** The other steps. Each renders a StepPanel with what it is given here. */
  children: (frame: StepPanelFrame) => ReactNode;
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
  // The Next button that was pressed is gone, so the focus moves to the step it opened.
  const [openedByNext, setOpenedByNext] = useState(false);
  const open = (next: LessonStep, byNext: boolean) => {
    setOpenedByNext(byNext);
    goTo(next);
  };
  const end = (
    <>
      <div className={styles.next}>
        <NextStep steps={steps} step={step} onStepChange={(next) => open(next, true)} />
      </div>
      {footer}
    </>
  );

  return (
    <article className={styles.frame} onPlayCapture={progress.onPlay}>
      <div className={styles.head}>
        {header}
        <StepNav steps={steps} step={step} onStepChange={(next) => open(next, false)} />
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
          <Fragment key={step}>{children({ end, focusOnOpen: openedByNext })}</Fragment>
        )}
        {player(listen ? 'large' : 'bar')}
        {listen && <div>{end}</div>}
      </section>
    </article>
  );
};
