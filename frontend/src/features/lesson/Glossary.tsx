import type { GlossaryItem } from '../../api/types';
import { ErrorText } from '../../components/ErrorText';
import styles from './LessonNotes.module.css';
import { SaveWordButton } from './SaveWordButton';
import type { SavedWords } from './useSavedWords';

interface GlossaryProps {
  items: GlossaryItem[];
  savedWords: SavedWords;
}

export const Glossary = ({ items, savedWords }: GlossaryProps) => {
  if (items.length === 0) return <p>This lesson has no glossary.</p>;
  return (
    <>
      <ErrorText error={savedWords.error} />
      <ul className={styles.list}>
        {items.map((item) => (
          <li key={item.word} className={styles.word}>
            <div className={styles.entry}>
              <span lang="ja" className={styles.ja}>
                {item.word}
              </span>{' '}
              <span lang="ja" className={styles.muted}>
                {item.reading}
              </span>
              <p>
                {item.meaning ?? 'No meaning found'}{' '}
                <span className={styles.muted}>
                  ({item.level ? `about ${item.level}` : 'not in the JLPT word list'})
                </span>
              </p>
            </div>
            <SaveWordButton small word={item.word} reading={item.reading} savedWords={savedWords} />
          </li>
        ))}
      </ul>
    </>
  );
};
