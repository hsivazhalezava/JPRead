import { useEffect, useRef, useState } from 'react';
import type { TextLesson } from '../../api/types';
import { Glossary } from './Glossary';
import { GrammarNotes } from './GrammarNotes';
import { ReadSentence } from './ReadSentence';
import styles from './ReadStep.module.css';
import { useOpenCard } from './useOpenCard';
import { useSavedWords } from './useSavedWords';

interface ReadStepProps {
  lesson: TextLesson;
  /** Sentence of the player, from 0. Null without audio. */
  current: number | null;
  furigana: boolean;
  onFuriganaChange: (on: boolean) => void;
}

export const ReadStep = ({ lesson, current, furigana, onFuriganaChange }: ReadStepProps) => {
  const [original, setOriginal] = useState(false);
  const card = useOpenCard();
  const savedWords = useSavedWords(lesson.id);
  const currentSentence = useRef<HTMLSpanElement>(null);
  const glossary = new Map(lesson.glossary.map((item) => [item.word, item]));
  const canShowOriginal = lesson.target_level !== 'N4'; // from N3 up (SPEC section 3)

  useEffect(() => {
    currentSentence.current?.scrollIntoView({ block: 'nearest' });
  }, [current]);

  const text = (
    <p lang="ja" className={furigana ? styles.text : `${styles.text} ${styles.noFurigana}`}>
      {lesson.sentences.map((sentence, position) => (
        <ReadSentence
          key={sentence.index}
          ref={position === current ? currentSentence : undefined}
          sentence={sentence}
          isCurrent={position === current}
          glossary={glossary}
          card={card}
          savedWords={savedWords}
        />
      ))}
    </p>
  );

  return (
    <>
      <label>
        <input
          type="checkbox"
          checked={furigana}
          onChange={(event) => onFuriganaChange(event.target.checked)}
        />{' '}
        Furigana
      </label>{' '}
      {canShowOriginal && (
        <label>
          <input
            type="checkbox"
            checked={original}
            onChange={(event) => setOriginal(event.target.checked)}
          />{' '}
          Original text
        </label>
      )}
      {lesson.sentences.some((s) => s.check_reading) && (
        <p>
          [check reading] means that the voice may read a word in that sentence differently from the
          furigana.
        </p>
      )}
      {original && canShowOriginal ? (
        <div className={styles.columns}>
          <section aria-label="Adapted text">
            <h2>Adapted</h2>
            {text}
          </section>
          <section aria-label="Original text">
            <h2>Original</h2>
            <p lang="ja" className={styles.original}>
              {lesson.source_text}
            </p>
          </section>
        </div>
      ) : (
        text
      )}
      <Glossary items={lesson.glossary} savedWords={savedWords} />
      <GrammarNotes notes={lesson.grammar_notes} />
    </>
  );
};
