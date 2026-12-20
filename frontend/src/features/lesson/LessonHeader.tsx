import type { ReactNode } from 'react';
import type { BookLesson, Lesson, TextLesson } from '../../api/types';
import { ButtonLink } from '../../components/ButtonLink';
import { LessonLabels } from '../../components/LessonLabels';
import { bookLevel, formatDate, sourceLabel, yearsBefore } from '../../utils/format';
import { makingRoute, newLessonRoute } from '../../utils/routes';
import styles from './LessonHeader.module.css';
import { LevelInfo } from './LevelInfo';

interface LessonHeaderProps {
  lesson: TextLesson;
}

export const LessonHeader = ({ lesson }: LessonHeaderProps) => {
  return (
    <HeaderLayout
      lesson={lesson}
      links={
        <>
          <LevelInfo lesson={lesson} />
          <ButtonLink small to={makingRoute(lesson.id)} className={styles.info}>
            How it was made
          </ButtonLink>
        </>
      }
    >
      {lesson.published_on && (
        <p className={styles.boxed}>
          Originally published <strong>{formatDate(lesson.published_on)}</strong> (
          {yearsBefore(lesson.published_on, lesson.lesson_date)})
        </p>
      )}
    </HeaderLayout>
  );
};

interface BookHeaderProps {
  lesson: BookLesson;
}

export const BookHeader = ({ lesson }: BookHeaderProps) => {
  return (
    <HeaderLayout lesson={lesson}>
      <p className={styles.boxed}>
        <strong>{bookLevel(lesson.book.level)}</strong>, the publisher&apos;s own scale
      </p>
    </HeaderLayout>
  );
};

interface HeaderLayoutProps {
  lesson: Lesson;
  links?: ReactNode;
  /** The box with the most important fact. */
  children: ReactNode;
}

const HeaderLayout = ({ lesson, links, children }: HeaderLayoutProps) => {
  const { part, parts_total: total } = lesson;
  return (
    <header className={styles.header}>
      <div className={styles.title}>
        <p className={styles.meta}>
          {sourceLabel(lesson.source)}, lesson of {formatDate(lesson.lesson_date)}
          {total > 1 && `, part ${part} of ${total}`}
        </p>
        <h1 lang="ja">{lesson.title}</h1>
        <LessonLabels lesson={lesson} />
      </div>
      <div className={styles.facts}>
        {children}
        <div className={styles.links}>
          {links}
          <ButtonLink small to={newLessonRoute}>
            Make another lesson
          </ButtonLink>
        </div>
      </div>
    </header>
  );
};
