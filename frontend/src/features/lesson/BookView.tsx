import type { BookLesson, LessonStep } from '../../api/types';
import { BookPlayer } from './BookPlayer';
import styles from './BookView.module.css';
import { FinishLesson } from './FinishLesson';
import { LessonFooter } from './LessonFooter';
import { LessonFrame } from './LessonFrame';
import { BookHeader } from './LessonHeader';
import { StepPanel } from './StepPanel';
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
  const { book } = lesson;

  return (
    <LessonFrame
      steps={STEPS}
      progress={progress}
      title={lesson.title}
      header={<BookHeader lesson={lesson} />}
      intro="Listen to the narration first. The book opens in the Read step."
      player={(layout) => <BookPlayer url={book.audio_url} layout={layout} />}
      footer={<LessonFooter lesson={lesson} linkText="The book on tadoku.org" />}
    >
      {(frame) => (
        <StepPanel frame={frame}>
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
          <FinishLesson row lesson={lesson} progress={progress} />
        </StepPanel>
      )}
    </LessonFrame>
  );
};
