import type { Ref } from 'react';
import type { GlossaryItem, Sentence } from '../../api/types';
import { RubyText } from '../../components/RubyText';
import { ReadingFlag } from './ReadingFlag';
import styles from './ReadStep.module.css';
import type { OpenCardState } from './useOpenCard';
import type { SavedWords } from './useSavedWords';
import { Word } from './Word';

const HAS_LETTERS = /\p{L}/u; // not punctuation, digits or spaces
// Japanese that can begin a line: not punctuation, small kana or the long vowel mark.
const CAN_START_LINE =
  /^(?![ぁぃぅぇぉっゃゅょゎァィゥェォッャュョヮー])[\p{sc=Han}\p{sc=Hiragana}\p{sc=Katakana}]/u;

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
    <>
      <span
        ref={ref}
        className={isCurrent ? styles.current : undefined}
        aria-current={isCurrent || undefined}
      >
        {sentence.tokens.length === 0 && sentence.ja}
        {sentence.tokens.map((token, i) =>
          HAS_LETTERS.test(token.surface) ? (
            <Word
              key={i}
              cardKey={`${sentence.index}-${i}`}
              card={card}
              token={token}
              glossaryItem={glossary.get(token.dictionary_form)}
              savedWords={savedWords}
              breakAfter={CAN_START_LINE.test(sentence.tokens[i + 1]?.surface ?? '')}
            />
          ) : (
            <RubyText key={i} spans={token.ruby} />
          ),
        )}
      </span>
      {/* Outside the highlight: the two colours are close. */}
      {sentence.check_reading && <ReadingFlag cardKey={`${sentence.index}-flag`} card={card} />}
    </>
  );
};
