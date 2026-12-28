import { useId, type ReactNode } from 'react';
import type { Lesson } from '../../api/types';
import { Button } from '../../components/Button';
import { ButtonLink } from '../../components/ButtonLink';
import { ErrorText } from '../../components/ErrorText';
import { sourceLabel } from '../../utils/format';
import { AppRoute } from '../../utils/routes';
import styles from './FinishLesson.module.css';
import { useFocusWhenDone } from './useFocusWhenDone';
import type { LessonProgress } from './useLessonProgress';

interface FinishLessonProps {
  lesson: Pick<Lesson, 'part' | 'parts_total' | 'source'>;
  progress: Pick<LessonProgress, 'done' | 'finish' | 'busy'>;
  /** What the learner did, shown when the lesson is done. */
  summary?: string;
  /** Shown when the lesson is done, such as the rating. */
  children?: ReactNode;
}

/** Has the Finish button. Once the lesson is done, it shows the summary and the rating instead. */
export const FinishLesson = ({ lesson, progress, summary, children }: FinishLessonProps) => {
  const { part, parts_total: total, source } = lesson;
  const { done, busy } = progress;
  const { target, finish } = useFocusWhenDone<HTMLHeadingElement>(progress);
  const titleId = useId();
  const nextPart = part < total && (
    <p>{`The next lesson from ${sourceLabel(source)} continues this text with part ${part + 1} of ${total}.`}</p>
  );

  return (
    <section aria-labelledby={titleId} className={styles.finish}>
      <div>
        <h2 id={titleId} ref={target} tabIndex={-1}>
          {done && (
            <span aria-hidden="true" className={styles.check}>
              ✓{' '}
            </span>
          )}
          {done ? 'Lesson finished' : 'Done with this lesson?'}
        </h2>
        {done ? (
          <p>It is marked Done in your Library. {summary}</p>
        ) : (
          <p className={styles.muted}>
            Finishing marks it Done in your Library. You can still come back to it.
          </p>
        )}
        {nextPart}
      </div>
      {done && children}
      {done ? (
        <ButtonLink to={AppRoute.LIBRARY} className={styles.button}>
          Back to the Library
        </ButtonLink>
      ) : (
        <Button variant="primary" className={styles.button} busy={busy} onClick={finish}>
          Finish lesson
        </Button>
      )}
    </section>
  );
};

interface ProgressErrorProps {
  error: string | null;
}

export const ProgressError = ({ error }: ProgressErrorProps) => {
  return <ErrorText error={error && `Your progress was not saved: ${error}`} />;
};
