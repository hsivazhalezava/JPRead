import { Link } from 'react-router';
import { lessonRoute } from '../../utils/routes';

interface FromLessonProps {
  id: string | null;
  title: string | null;
}

/** The lesson where a word or pattern was first met. A dash once that lesson is deleted. */
export const FromLesson = ({ id, title }: FromLessonProps) => {
  if (id === null) return '-';
  return (
    <Link to={lessonRoute(id)} lang="ja" title={title ?? undefined}>
      {title}
    </Link>
  );
};
