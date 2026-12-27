import { Fragment } from 'react';
import type { Lesson } from '../../api/types';
import styles from './LessonFooter.module.css';

interface LessonFooterProps {
  lesson: Pick<Lesson, 'attribution' | 'url' | 'dictionary_credit'>;
  linkText: string;
  /** Who reads the audio, if the attribution does not say it. */
  voice?: string | null;
}

export const LessonFooter = ({ lesson, linkText, voice }: LessonFooterProps) => {
  return (
    <footer className={styles.footer}>
      <p>
        <Attribution lesson={lesson} />
        {lesson.url && (
          <>
            {' '}
            <a href={lesson.url}>{linkText}</a>.
          </>
        )}
        {voice && (
          <>
            {' '}
            Voice: <span lang="ja">{voice}</span>.
          </>
        )}
      </p>
      {lesson.dictionary_credit && <p>Dictionary: {lesson.dictionary_credit}</p>}
    </footer>
  );
};

const LICENCE = /(CC [^(),;]+) \((https?:[^)]+)\)/;

/** The text of the API without its long addresses: the original has a link after it, and the name
 *  of a licence becomes the link to it. */
const Attribution = ({ lesson }: Pick<LessonFooterProps, 'lesson'>) => {
  const text = lesson.url ? lesson.attribution.replace(`, ${lesson.url}`, '') : lesson.attribution;
  // Text, licence, address, text, licence, address, ..., text
  const parts = text.split(LICENCE);
  return parts.map((part, i) => {
    if (i % 3 === 0) return <Fragment key={i}>{part}</Fragment>;
    if (i % 3 === 2) return null;
    return (
      <a key={i} href={parts[i + 1]}>
        {part}
      </a>
    );
  });
};
