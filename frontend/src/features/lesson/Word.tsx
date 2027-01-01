import { useRef } from 'react';
import type { GlossaryItem, GrammarNote, Token } from '../../api/types';
import { RubyText } from '../../components/RubyText';
import { classNames } from '../../utils/classNames';
import { CardAnchor } from './CardAnchor';
import styles from './Word.module.css';
import type { OpenCardState } from './useOpenCard';
import type { WordLists } from './useWordLists';
import { WordCard } from './WordCard';

interface WordProps {
  /** Unique among all cards of the text. */
  cardId: string;
  openCard: OpenCardState;
  /** As written in the text, with its endings. */
  surface: string;
  /** The first part, which has the dictionary form and the forms. */
  token: Token;
  parts: Token[];
  targetLevel: string;
  glossaryItem: GlossaryItem | undefined;
  /** Notes on a phrase that contains this word. */
  grammarNotes: GrammarNote[];
  onOpenNote: (note: GrammarNote) => void;
  wordLists: WordLists;
}

/** A word in the text, with its card. */
export const Word = ({
  cardId,
  openCard,
  surface,
  token,
  parts,
  targetLevel,
  glossaryItem,
  grammarNotes,
  onOpenNote,
  wordLists,
}: WordProps) => {
  const triggerRef = useRef<HTMLSpanElement>(null);
  const close = () => {
    triggerRef.current?.focus(); // the close button unmounts with the card
    openCard.close();
  };
  return (
    <CardAnchor
      cardId={cardId}
      openCard={openCard}
      triggerRef={triggerRef}
      getTriggerClassName={(isOpen) => classNames(styles.text, isOpen && styles.open)}
      triggerContent={<RubyText spans={parts.flatMap((part) => part.ruby)} />}
    >
      <WordCard
        surface={surface}
        token={token}
        targetLevel={targetLevel}
        glossaryItem={glossaryItem}
        grammarNotes={grammarNotes}
        onOpenNote={(note) => {
          openCard.close();
          onOpenNote(note);
        }}
        wordLists={wordLists}
        onClose={openCard.pinned ? close : undefined}
      />
    </CardAnchor>
  );
};
