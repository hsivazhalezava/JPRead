import { useEffect, useRef, useState } from 'react';
import type { Sentence, TextLesson } from '../../api/types';
import { RubyText } from '../../components/RubyText';
import { Glossary } from './Glossary';
import { GrammarNotes } from './GrammarNotes';
import styles from './ReadStep.module.css';
import { Word } from './Word';

const HAS_LETTERS = /\p{L}/u; // not punctuation, digits or spaces

interface OpenCard {
  key: string;
  pinned: boolean;
}

interface ReadStepProps {
  lesson: TextLesson;
  /** Sentence of the player, from 0. Null without audio. */
  current: number | null;
  furigana: boolean;
  onFuriganaChange: (on: boolean) => void;
}

export const ReadStep = ({ lesson, current, furigana, onFuriganaChange }: ReadStepProps) => {
  const [original, setOriginal] = useState(false);
  const [card, setCard] = useState<OpenCard | null>(null);
  const currentSentence = useRef<HTMLSpanElement>(null);
  const glossary = new Map(lesson.glossary.map((item) => [item.word, item]));
  const canShowOriginal = lesson.target_level !== 'N4'; // from N3 up (SPEC section 3)

  useEffect(() => {
    currentSentence.current?.scrollIntoView({ block: 'nearest' });
  }, [current]);

  useEffect(() => {
    const onKeyDown = (event: KeyboardEvent) => {
      if (event.key === 'Escape') setCard(null);
    };
    const onPointerDown = (event: PointerEvent) => {
      const inside = event.target instanceof Element && event.target.closest('[data-word-open]');
      if (!inside) setCard(null);
    };
    window.addEventListener('keydown', onKeyDown);
    window.addEventListener('pointerdown', onPointerDown);
    return () => {
      window.removeEventListener('keydown', onKeyDown);
      window.removeEventListener('pointerdown', onPointerDown);
    };
  }, []);

  const renderSentence = (sentence: Sentence, position: number) => {
    const isCurrent = position === current;
    return (
      <span
        key={sentence.index}
        ref={isCurrent ? currentSentence : undefined}
        className={isCurrent ? styles.current : undefined}
        aria-current={isCurrent || undefined}
      >
        {sentence.tokens.length === 0 && sentence.ja}
        {sentence.tokens.map((token, i) => {
          if (!HAS_LETTERS.test(token.surface)) return <RubyText key={i} spans={token.ruby} />;
          const key = `${sentence.index}-${i}`;
          return (
            <Word
              key={i}
              token={token}
              glossaryItem={glossary.get(token.dictionary_form)}
              open={card?.key === key}
              onHover={(inside) =>
                setCard((old) => {
                  if (old?.pinned) return old;
                  return inside ? { key, pinned: false } : null;
                })
              }
              onToggle={() =>
                setCard((old) => (old?.key === key && old.pinned ? null : { key, pinned: true }))
              }
            />
          );
        })}
        {sentence.check_reading && (
          <small className={styles.checkReading} lang="en">
            {' '}
            [check reading]{' '}
          </small>
        )}
      </span>
    );
  };

  const text = (
    <p lang="ja" className={furigana ? styles.text : `${styles.text} ${styles.noFurigana}`}>
      {lesson.sentences.map(renderSentence)}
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
      <Glossary items={lesson.glossary} />
      <GrammarNotes notes={lesson.grammar_notes} />
    </>
  );
};
