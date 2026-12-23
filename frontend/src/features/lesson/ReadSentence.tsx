import type { Ref } from 'react';
import type { GlossaryItem, GrammarNote, Sentence } from '../../api/types';
import { RubyText } from '../../components/RubyText';
import { grammarRuns, type MarkedToken } from './grammarMarks';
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
  grammarNotes: GrammarNote[];
  /** Mark the phrases of the grammar notes. */
  showGrammar: boolean;
  onOpenNote: (note: GrammarNote) => void;
  card: OpenCardState;
  savedWords: SavedWords;
}

export const ReadSentence = ({
  ref,
  sentence,
  isCurrent,
  glossary,
  grammarNotes,
  showGrammar,
  onOpenNote,
  card,
  savedWords,
}: ReadSentenceProps) => {
  const showToken = ({ token, position }: MarkedToken, notes: GrammarNote[]) =>
    HAS_LETTERS.test(token.surface) ? (
      <Word
        key={position}
        cardKey={`${sentence.index}-${position}`}
        card={card}
        token={token}
        glossaryItem={glossary.get(token.dictionary_form)}
        grammarNotes={notes}
        onOpenNote={onOpenNote}
        savedWords={savedWords}
        breakAfter={CAN_START_LINE.test(sentence.tokens[position + 1]?.surface ?? '')}
      />
    ) : (
      <RubyText key={position} spans={token.ruby} />
    );
  return (
    <>
      <span
        ref={ref}
        className={isCurrent ? styles.current : undefined}
        aria-current={isCurrent || undefined}
      >
        {sentence.tokens.length === 0 && sentence.ja}
        {grammarRuns(sentence, grammarNotes).map(({ notes, tokens }) => (
          // The same element with the switch off, so that an open card stays.
          <span
            key={tokens[0]?.position}
            className={showGrammar && notes.length > 0 ? styles.grammar : undefined}
          >
            {tokens.map((token) => showToken(token, notes))}
          </span>
        ))}
      </span>
      {/* Outside the highlight: the two colours are close. */}
      {sentence.check_reading && <ReadingFlag cardKey={`${sentence.index}-flag`} card={card} />}
    </>
  );
};
