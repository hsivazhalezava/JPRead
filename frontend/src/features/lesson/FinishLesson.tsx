import type { ReactNode } from 'react';
import type { Lesson } from '../../api/types';
import { Button } from '../../components/Button';
import { ErrorText } from '../../components/ErrorText';
import { sourceLabel } from '../../utils/format';
import type { LessonProgress } from './useLessonProgress';

interface FinishLessonProps {
  lesson: Pick<Lesson, 'part' | 'parts_total' | 'source'>;
  progress: Pick<LessonProgress, 'done' | 'finish' | 'busy'>;
  children?: ReactNode;
}

/** The end of the last step. */
export const FinishLesson = ({ lesson, progress, children }: FinishLessonProps) => {
  const { part, parts_total: total, source } = lesson;
  return (
    <section aria-label="Finish">
      {progress.done ? (
        <p role="status">This lesson is done.</p>
      ) : (
        <Button variant="primary" busy={progress.busy} onClick={progress.finish}>
          Finish lesson
        </Button>
      )}
      {part < total && (
        <p>
          The next lesson from {sourceLabel(source)} continues this text with part {part + 1} of{' '}
          {total}.
        </p>
      )}
      {children}
    </section>
  );
};

interface ProgressErrorProps {
  error: string | null;
}

export const ProgressError = ({ error }: ProgressErrorProps) => {
  return <ErrorText error={error && `Your progress was not saved: ${error}`} />;
};
