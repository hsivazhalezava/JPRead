import { Link } from 'react-router';
import type { TextLesson } from '../../api/types';
import { LessonLabels } from '../../components/LessonLabels';
import { formatDate, sourceLabel, yearsBefore } from '../../utils/format';
import { makingRoute } from '../../utils/routes';
import { LevelInfo } from './LevelInfo';

interface LessonHeaderProps {
  lesson: TextLesson;
}

export const LessonHeader = ({ lesson }: LessonHeaderProps) => {
  return (
    <header>
      <h1 lang="ja">{lesson.title}</h1>
      <p>
        Lesson of {formatDate(lesson.lesson_date)}, from {sourceLabel(lesson.source)}
      </p>
      {lesson.published_on && (
        <p>
          <strong>
            Originally published {formatDate(lesson.published_on)} (
            {yearsBefore(lesson.published_on, lesson.lesson_date)})
          </strong>
        </p>
      )}
      <LessonLabels lesson={lesson} />
      <LevelInfo lesson={lesson} />
      <p>
        <Link to={makingRoute(lesson.id)}>How it was made</Link>
      </p>
    </header>
  );
};
