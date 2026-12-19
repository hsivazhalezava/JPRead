import type { BookLesson, LessonStep } from '../../api/types';
import { bookLevel, formatDate, sourceLabel } from '../../utils/format';
import { BookPlayer } from './BookPlayer';
import styles from './BookView.module.css';
import { FinishLesson, ProgressError } from './FinishLesson';
import { LessonFooter } from './LessonFooter';
import { NextStep, STEP_NAMES, StepNav } from './StepNav';
import { useLessonProgress } from './useLessonProgress';

const STEPS: LessonStep[] = ['listen', 'read'];

// Fit the width: the first is for Chrome, the second for Firefox.
const FIT_WIDTH = '#view=FitH&zoom=page-width';

interface BookViewProps {
  lesson: BookLesson;
}

/** A Tadoku book with its own narration, shown unmodified: no furigana, lookup or translation. */
export const BookView = ({ lesson }: BookViewProps) => {
  const progress = useLessonProgress(lesson, STEPS);
  const { step, goTo } = progress;
  const { book } = lesson;

  return (
    <article onPlayCapture={progress.onPlay}>
      <header>
        <h1 lang="ja">{lesson.title}</h1>
        <p>
          Lesson of {formatDate(lesson.lesson_date)}, from {sourceLabel(lesson.source)}
        </p>
        <p>{bookLevel(book.level)}. The levels are the publisher&apos;s own.</p>
      </header>
      <StepNav steps={STEPS} step={step} onStepChange={goTo} />
      <ProgressError error={progress.error} />
      <BookPlayer url={book.audio_url} />
      <section aria-label={STEP_NAMES[step]}>
        {step === 'read' ? (
          <>
            <iframe
              className={styles.pdf}
              src={book.pdf_url + FIT_WIDTH}
              title={`${lesson.title} (PDF)`}
            />
            <p>
              <a href={book.pdf_url} target="_blank" rel="noreferrer">
                Open the book in a new tab
              </a>
            </p>
          </>
        ) : (
          <p>Listen first. The book opens in the Read step.</p>
        )}
      </section>
      <NextStep steps={STEPS} step={step} onStepChange={goTo} />
      {step === STEPS.at(-1) && <FinishLesson lesson={lesson} progress={progress} />}
      <LessonFooter lesson={lesson} linkText="The book on tadoku.org" />
    </article>
  );
};
