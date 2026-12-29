import { useState, type ReactNode } from 'react';
import type { BookLesson, Lesson, TextLesson } from '../../api/types';
import { Button } from '../../components/Button';
import { ButtonLink } from '../../components/ButtonLink';
import { LessonLabels } from '../../components/LessonLabels';
import { bookLevel, formatDate, sourceLabel, yearsBefore } from '../../utils/format';
import { lessonRoute, makingRoute } from '../../utils/routes';
import styles from './LessonHeader.module.css';
import { LevelInfo } from './LevelInfo';
import { RemakePanel } from './RemakePanel';

interface LessonHeaderProps {
  lesson: TextLesson;
  /** Gets the id of the new run. */
  onRemakeStarted: (runId: string) => Promise<void>;
}

export const LessonHeader = ({ lesson, onRemakeStarted }: LessonHeaderProps) => {
  const [remaking, setRemaking] = useState(false);
  return (
    <>
      <HeaderLayout lesson={lesson} level={<LevelInfo lesson={lesson} />}>
        {lesson.published_on && (
          <p>
            Originally published <strong>{formatDate(lesson.published_on)}</strong>{' '}
            <span className={styles.ago}>
              ({yearsBefore(lesson.published_on, lesson.lesson_date)})
            </span>
          </p>
        )}
        <div className={styles.actions}>
          <ButtonLink to={makingRoute(lesson.id)}>How it was made</ButtonLink>
          {lesson.newer_id ? (
            <ButtonLink variant="primary" to={lessonRoute(lesson.newer_id)}>
              Open the newer lesson
            </ButtonLink>
          ) : (
            <Button variant="primary" aria-haspopup="dialog" onClick={() => setRemaking(true)}>
              <RemakeIcon />
              Remake lesson
            </Button>
          )}
        </div>
      </HeaderLayout>
      <RemakePanel
        lesson={lesson}
        open={remaking}
        onClose={() => setRemaking(false)}
        onStarted={onRemakeStarted}
      />
    </>
  );
};

const RemakeIcon = () => (
  <svg viewBox="0 0 24 24" aria-hidden="true" fill="none" stroke="currentColor" strokeWidth={2.2}>
    <path d="M4 12a8 8 0 0 1 14-5.3L20 9M20 4v5h-5M20 12a8 8 0 0 1-14 5.3L4 15M4 20v-5h5" />
  </svg>
);

interface BookHeaderProps {
  lesson: BookLesson;
}

export const BookHeader = ({ lesson }: BookHeaderProps) => {
  return (
    <HeaderLayout lesson={lesson}>
      <p className={styles.scale}>
        <strong>{bookLevel(lesson.book.level)}</strong>, <span>the publisher&apos;s own scale</span>
      </p>
    </HeaderLayout>
  );
};

interface HeaderLayoutProps {
  lesson: Lesson;
  /** Before the labels. */
  level?: ReactNode;
  /** At the other end: facts and actions. */
  children: ReactNode;
}

const HeaderLayout = ({ lesson, level, children }: HeaderLayoutProps) => {
  const { part, parts_total: total } = lesson;
  return (
    <header className={styles.header}>
      <div className={styles.title}>
        <p className={styles.meta}>
          {sourceLabel(lesson.source)}, lesson of {formatDate(lesson.lesson_date)}
          {total > 1 && `, part ${part} of ${total}`}
        </p>
        <h1 lang="ja">{lesson.title}</h1>
        <div className={styles.level}>
          {level}
          <LessonLabels lesson={lesson} isOutdated={lesson.newer_id !== null} />
        </div>
      </div>
      <div className={styles.facts}>{children}</div>
    </header>
  );
};
