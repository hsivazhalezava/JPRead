import { Source, type LessonSummary } from '../../api/types';
import { formatShortDate } from '../../utils/format';
import styles from './DeleteLesson.module.css';
import { STATUS_NAMES } from './filters';

const TEXT_DELETED = [
  'Your progress, rating, translations and coach feedback',
  'The audio and How it was made',
  'Attempts at this text that stopped before the lesson was made',
];
const TEXT_KEPT = [
  'Your saved words, known words and known grammar',
  'The AI requests and their cost, because the limits count them',
  'The traces in Langfuse, if you use it',
];
const BOOK_DELETED = ['Your progress', 'The PDF and the narration'];

interface DeletionDetailsProps {
  lesson: LessonSummary;
  /** All lessons of its text, this one too. */
  lessons: LessonSummary[];
}

/** What is deleted with a lesson, and what stays. */
export const DeletionDetails = ({ lesson, lessons }: DeletionDetailsProps) => {
  const isBook = lesson.source === Source.TADOKU;
  const parts = [...lessons].sort((a, b) => a.part - b.part);
  return (
    <div className={styles.details}>
      {lesson.parts_total > 1 && (
        <>
          <p>The lessons of one text are deleted together:</p>
          <ul aria-label="Lessons of this text">
            {parts.map((l) => (
              <li key={l.id}>
                Part {l.part} of {l.parts_total}, {formatShortDate(l.lesson_date)},{' '}
                {STATUS_NAMES[l.status]}
              </li>
            ))}
          </ul>
        </>
      )}
      <Items title="What is deleted" items={isBook ? BOOK_DELETED : TEXT_DELETED} />
      {!isBook && <Items title="What stays" items={TEXT_KEPT} />}
    </div>
  );
};

interface ItemsProps {
  title: string;
  items: string[];
}

const Items = ({ title, items }: ItemsProps) => {
  return (
    <>
      <h3>{title}</h3>
      <ul>
        {items.map((item) => (
          <li key={item}>{item}</li>
        ))}
      </ul>
    </>
  );
};
