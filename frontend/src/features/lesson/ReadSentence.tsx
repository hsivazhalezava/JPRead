import type { Ref } from 'react';
import type { GlossaryItem, Sentence } from '../../api/types';
import { RubyText } from '../../components/RubyText';
import styles from './ReadStep.module.css';
import type { OpenCardState } from './useOpenCard';
import type { SavedWords } from './useSavedWords';
import { Word } from './Word';

const HAS_LETTERS = /\p{L}/u; // not punctuation, digits or spaces

interface ReadSentenceProps {
  ref?: Ref<HTMLSpanElement>;
  sentence: Sentence;
  isCurrent: boolean;
  glossary: Map<string, GlossaryItem>;
  card: OpenCardState;
  savedWords: SavedWords;
}

export const ReadSentence = ({
  ref,
  sentence,
  isCurrent,
  glossary,
  card,
  savedWords,
}: ReadSentenceProps) => {
  return (
    <span
      ref={ref}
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
            savedWords={savedWords}
            open={card.openKey === key}
            onHover={(inside) => card.hover(key, inside)}
            onToggle={() => card.toggle(key)}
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
