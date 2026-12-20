import type { GrammarNote } from '../../api/types';
import { Disclosure } from '../../components/Disclosure';
import styles from './LessonNotes.module.css';

interface GrammarNotesProps {
  notes: GrammarNote[];
}

export const GrammarNotes = ({ notes }: GrammarNotesProps) => {
  if (notes.length === 0) return <p>This lesson has no grammar notes.</p>;
  return (
    <ul className={styles.list}>
      {notes.map((note) => (
        <li key={`${note.sentence}-${note.pattern}`}>
          <Disclosure
            className={styles.note}
            summary={
              <span className={styles.summary}>
                <span lang="ja" className={styles.ja}>
                  {note.pattern}
                </span>
                <span lang="ja" className={styles.muted}>
                  {note.phrase}
                </span>
              </span>
            }
          >
            <p className={styles.explanation}>
              {note.explanation}{' '}
              <span className={styles.muted}>In sentence {note.sentence} of the text.</span>
            </p>
          </Disclosure>
        </li>
      ))}
    </ul>
  );
};
