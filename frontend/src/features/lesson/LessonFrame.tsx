import { Fragment, useState, type ReactNode } from 'react';
import type { LessonStep } from '../../api/types';
import { Button } from '../../components/Button';
import { ButtonLink } from '../../components/ButtonLink';
import { classNames } from '../../utils/classNames';
import { formatDate } from '../../utils/format';
import { newLessonRoute } from '../../utils/routes';
import { ProgressError } from './FinishLesson';
import styles from './LessonFrame.module.css';
import { ChevronIcon } from './PlayerIcons';
import type { PlayerLayout } from './PlayerFrame';
import type { StepPanelFrame } from './StepPanel';
import { NextStep, STEP_NAMES, StepNav } from './StepNav';
import type { LessonProgress } from './useLessonProgress';

interface LessonFrameProps {
  steps: readonly LessonStep[];
  progress: LessonProgress;
  /** Japanese, shown beside the steps while the header is hidden. */
  title: string;
  /** When the original came out, shown with the title. */
  publishedOn?: string | null;
  header: ReactNode;
  /** Above the player in Listen, where the text is hidden. */
  intro: string;
  /** Listen in the middle of the window, not at the top. */
  centred?: boolean;
  player: (layout: PlayerLayout, openStep: (step: LessonStep) => void) => ReactNode;
  /** The credits. At the end of the content in every step, and scrolls with it. */
  footer: ReactNode;
  /** The other steps. Each renders a StepPanel with what it is given here, a book its reader. */
  children: (frame: StepPanelFrame) => ReactNode;
}

/** The screen of a lesson: header, steps, the open step, and the player under or inside it. */
export const LessonFrame = ({
  steps,
  progress,
  title,
  publishedOn,
  header,
  intro,
  centred = false,
  player,
  footer,
  children,
}: LessonFrameProps) => {
  const { step, goTo } = progress;
  const listen = step === 'listen';
  // The button that was pressed inside a step is gone, so the focus moves to the step it opened.
  const [openedByButton, setOpenedByButton] = useState(false);
  const [details, setDetails] = useState(false);
  const open = (next: LessonStep, byButton: boolean) => {
    setOpenedByButton(byButton);
    goTo(next);
  };
  const openStep = (next: LessonStep) => open(next, true);
  const next = (
    <div className={styles.next}>
      <NextStep steps={steps} step={step} onStepChange={openStep} />
    </div>
  );

  return (
    <article className={styles.frame} onPlayCapture={progress.onPlay}>
      {details && <div className={styles.details}>{header}</div>}
      <div className={styles.bar}>
        <StepNav steps={steps} step={step} onStepChange={(next) => open(next, false)} />
        {!details && (
          <h1 lang="ja" title={title} className={styles.title}>
            {title}
          </h1>
        )}
        {!details && publishedOn && (
          <span className={styles.published}>Published {formatDate(publishedOn)}</span>
        )}
        <Button
          variant="link"
          aria-expanded={details}
          className={styles.toggle}
          onClick={() => setDetails(!details)}
        >
          {details ? 'Hide lesson details' : 'Show lesson details'}
          <ChevronIcon up={details} />
        </Button>
        <ButtonLink to={newLessonRoute} className={styles.another}>
          Make another lesson
        </ButtonLink>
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
        className={classNames(
          styles.step,
          listen && styles.listen,
          listen && centred && styles.centred,
        )}
      >
        {listen ? (
          <p className={styles.intro}>{intro}</p>
        ) : (
          <Fragment key={step}>
            {children({
              next,
              footer,
              focusOnOpen: openedByButton,
            })}
          </Fragment>
        )}
        {player(listen ? 'large' : 'bar', openStep)}
        {listen && next}
        {listen && footer}
      </section>
    </article>
  );
};
