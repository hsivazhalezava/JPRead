import { useEffect, useId, useRef, type ReactNode } from 'react';
import type { Lesson } from '../../api/types';
import { Button } from '../../components/Button';
import { ButtonLink } from '../../components/ButtonLink';
import { ErrorText } from '../../components/ErrorText';
import { classNames } from '../../utils/classNames';
import { sourceLabel } from '../../utils/format';
import { AppRoute } from '../../utils/routes';
import styles from './FinishLesson.module.css';
import type { LessonProgress } from './useLessonProgress';

interface FinishLessonProps {
  lesson: Pick<Lesson, 'part' | 'parts_total' | 'source'>;
  progress: Pick<LessonProgress, 'done' | 'finish' | 'busy'>;
  /** The button beside the text, for a wide place. */
  row?: boolean;
  /** What the learner did, shown when the lesson is done. */
  summary?: string;
  /** Shown when the lesson is done, such as the rating. */
  children?: ReactNode;
}

/** The end of the last step. */
export const FinishLesson = ({
  lesson,
  progress,
  row = false,
  summary,
  children,
}: FinishLessonProps) => {
  const { part, parts_total: total, source } = lesson;
  const { done, busy, finish } = progress;
  const titleId = useId();
  const title = useRef<HTMLHeadingElement>(null);
  const pressed = useRef(false);
  // The Finish button that was pressed is gone, so the focus moves to what replaced it.
  useEffect(() => {
    if (done && pressed.current) title.current?.focus();
  }, [done]);

  const nextPart = part < total && (
    <p>{`The next lesson from ${sourceLabel(source)} continues this text with part ${part + 1} of ${total}.`}</p>
  );

  return (
    <section aria-labelledby={titleId} className={classNames(styles.finish, row && styles.row)}>
      <div>
        <h2 id={titleId} ref={title} tabIndex={-1}>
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
          Open Library
        </ButtonLink>
      ) : (
        <Button
          variant="primary"
          className={styles.button}
          busy={busy}
          onClick={() => {
            pressed.current = true;
            finish();
          }}
        >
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
