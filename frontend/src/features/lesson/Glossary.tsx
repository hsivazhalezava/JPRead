import type { GlossaryItem } from '../../api/types';
import { ErrorText } from '../../components/ErrorText';
import { isAbove } from '../../utils/levels';
import styles from './LessonNotes.module.css';
import type { WordLists } from './useWordLists';
import { WordToggles } from './WordToggles';

interface GlossaryProps {
  items: GlossaryItem[];
  targetLevel: string;
  wordLists: WordLists;
}

export const Glossary = ({ items, targetLevel, wordLists }: GlossaryProps) => {
  if (items.length === 0) return <p>This lesson has no glossary.</p>;
  return (
    <>
      <ErrorText error={wordLists.saved.error ?? wordLists.known.error} />
      <ul className={styles.list}>
        {items.map((item) => (
          <li key={item.word} className={styles.word}>
            <div className={styles.entry}>
              <span lang="ja" className={styles.ja}>
                {item.word}
              </span>{' '}
              <span lang="ja" className={styles.reading}>
                {item.reading}
              </span>
              <p>
                {item.meaning ?? 'No meaning found'}{' '}
                <span className={styles.muted}>
                  ({item.level ? `about ${item.level}` : 'not in the JLPT word list'})
                </span>
              </p>
            </div>
            {/* Only words above the target level are hard. An N1 glossary has N1 words too. */}
            <WordToggles
              word={item.word}
              reading={item.reading}
              canMarkAsKnown={item.level === null || isAbove(item.level, targetLevel)}
              wordLists={wordLists}
            />
          </li>
        ))}
      </ul>
    </>
  );
};
