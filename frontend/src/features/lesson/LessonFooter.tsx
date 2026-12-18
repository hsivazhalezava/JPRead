import type { Lesson } from '../../api/types';

interface LessonFooterProps {
  lesson: Pick<Lesson, 'attribution' | 'url' | 'dictionary_credit'>;
  linkText: string;
}

export const LessonFooter = ({ lesson, linkText }: LessonFooterProps) => {
  return (
    <footer>
      <p>{lesson.attribution}</p>
      {lesson.url && (
        <p>
          <a href={lesson.url}>{linkText}</a>
        </p>
      )}
      {lesson.dictionary_credit && <p>Dictionary: {lesson.dictionary_credit}</p>}
    </footer>
  );
};
