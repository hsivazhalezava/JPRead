import { useRef } from 'react';
import type { GlossaryItem, GrammarNote, Token } from '../../api/types';
import { RubyText } from '../../components/RubyText';
import { classNames } from '../../utils/classNames';
import { CardAnchor } from './CardAnchor';
import styles from './Word.module.css';
import type { OpenCardState } from './useOpenCard';
import type { SavedWords } from './useSavedWords';
import { WordCard } from './WordCard';

interface WordProps {
  /** Of this word, among all words of the text. */
  cardKey: string;
  card: OpenCardState;
  token: Token;
  glossaryItem: GlossaryItem | undefined;
  /** The notes whose phrase has this word. */
  grammarNotes: GrammarNote[];
  onOpenNote: (note: GrammarNote) => void;
  savedWords: SavedWords;
  breakAfter: boolean;
}

/** A word in the text, with its card. */
export const Word = ({
  cardKey,
  card,
  token,
  glossaryItem,
  grammarNotes,
  onOpenNote,
  savedWords,
  breakAfter,
}: WordProps) => {
  const button = useRef<HTMLSpanElement>(null);
  const close = () => {
    button.current?.focus(); // the close button is gone
    card.close();
  };
  return (
    <CardAnchor
      cardKey={cardKey}
      card={card}
      button={button}
      breakAfter={breakAfter}
      className={(open) => classNames(styles.text, open && styles.open)}
      trigger={<RubyText spans={token.ruby} />}
    >
      <WordCard
        token={token}
        glossaryItem={glossaryItem}
        grammarNotes={grammarNotes}
        onOpenNote={(note) => {
          card.close();
          onOpenNote(note);
        }}
        savedWords={savedWords}
        onClose={card.pinned ? close : undefined}
      />
    </CardAnchor>
  );
};
