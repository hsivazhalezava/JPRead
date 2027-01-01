import type { Ref } from 'react';
import type { GlossaryItem, GrammarNote, Sentence, Token } from '../../api/types';
import { RubyText } from '../../components/RubyText';
import { grammarRuns, type TextWord } from './grammarMarks';
import { ReadingFlag } from './ReadingFlag';
import styles from './ReadStep.module.css';
import type { OpenCardState } from './useOpenCard';
import type { WordLists } from './useWordLists';
import { Word } from './Word';

const HAS_LETTERS = /\p{L}/u; // not punctuation, digits or spaces
// These marks fill only the left half of their width, which leaves a gap after them.
const ENDS_IN_GAP = /[。、」』）】〉》]\s*$/u;

interface ReadSentenceProps {
  ref?: Ref<HTMLSpanElement>;
  sentence: Sentence;
  targetLevel: string;
  isCurrent: boolean;
  glossary: Map<string, GlossaryItem>;
  grammarNotes: GrammarNote[];
  highlightGrammar: boolean;
  onOpenNote: (note: GrammarNote) => void;
  openCard: OpenCardState;
  wordLists: WordLists;
}

export const ReadSentence = ({
  ref,
  sentence,
  targetLevel,
  isCurrent,
  glossary,
  grammarNotes,
  highlightGrammar,
  onOpenNote,
  openCard,
  wordLists,
}: ReadSentenceProps) => {
  // Words with the same spelling but different readings are different words.
  const glossaryItem = (token: Token) => {
    const item = glossary.get(token.dictionary_form);
    return item?.reading === token.reading ? item : undefined;
  };
  const showWord = ({ surface, token, parts, position }: TextWord, notes: GrammarNote[]) =>
    HAS_LETTERS.test(token.surface) ? (
      <Word
        key={position}
        cardId={`${sentence.index}-${position}`}
        openCard={openCard}
        surface={surface}
        token={token}
        parts={parts}
        targetLevel={targetLevel}
        glossaryItem={glossaryItem(token)}
        grammarNotes={notes}
        onOpenNote={onOpenNote}
        wordLists={wordLists}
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
        {grammarRuns(sentence, grammarNotes).map(({ notes, words }) => (
          // Kept without the highlight too: removing the span would remount its words.
          <span
            key={words[0]?.position}
            className={highlightGrammar && notes.length > 0 ? styles.grammar : undefined}
          >
            {words.map((word) => showWord(word, notes))}
          </span>
        ))}
      </span>
      {/* Outside the highlight of the current sentence, because their colours are similar. */}
      {sentence.check_reading && (
        <ReadingFlag
          cardId={`${sentence.index}-flag`}
          openCard={openCard}
          sentenceNumber={sentence.index}
          afterPunctuation={ENDS_IN_GAP.test(sentence.ja)}
        />
      )}
    </>
  );
};
