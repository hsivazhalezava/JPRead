import { useSearchParams } from 'react-router';
import type { BookLesson } from '../../api/types';
import { bookLevel, formatDate, sourceLabel } from '../../utils/format';
import { BookPlayer } from './BookPlayer';
import styles from './BookView.module.css';

// Fit the width: the first is for Chrome, the second for Firefox.
const FIT_WIDTH = '#view=FitH&zoom=page-width';

interface BookViewProps {
  lesson: BookLesson;
}

/** A Tadoku book with its own narration, shown unmodified: no furigana, lookup or translation. */
export const BookView = ({ lesson }: BookViewProps) => {
  const [params, setParams] = useSearchParams();
  const reading = params.get('step') === 'read';
  const goTo = (step: 'listen' | 'read') => void setParams({ step }, { replace: true });
  const { book } = lesson;

  return (
    <article>
      <header>
        <h1 lang="ja">{lesson.title}</h1>
        <p>
          Lesson of {formatDate(lesson.lesson_date)}, from {sourceLabel(lesson.source)}
        </p>
        <p>{bookLevel(book.level)}. The levels are the publisher&apos;s own.</p>
      </header>
      <nav aria-label="Lesson steps">
        <button
          type="button"
          aria-current={reading ? undefined : 'step'}
          disabled={!reading}
          onClick={() => goTo('listen')}
        >
          1. Listen
        </button>
        <button
          type="button"
          aria-current={reading ? 'step' : undefined}
          disabled={reading}
          onClick={() => goTo('read')}
        >
          2. Read
        </button>
      </nav>
      <BookPlayer url={book.audio_url} />
      {reading ? (
        <section aria-label="Read">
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
        </section>
      ) : (
        <section aria-label="Listen">
          <p>Listen first. The book opens in the Read step.</p>
          <p>
            <button type="button" onClick={() => goTo('read')}>
              Next: Read
            </button>
          </p>
        </section>
      )}
      <footer>
        <p>{lesson.attribution}</p>
        {lesson.url && (
          <p>
            <a href={lesson.url}>The book on tadoku.org</a>
          </p>
        )}
      </footer>
    </article>
  );
};
