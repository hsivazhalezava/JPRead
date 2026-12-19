import { useRef, useState, type KeyboardEvent } from 'react';
import type { GlossaryItem, Token } from '../../api/types';
import { RubyText } from '../../components/RubyText';
import styles from './Word.module.css';
import type { SavedWords } from './useSavedWords';
import { WordCard } from './WordCard';

interface WordProps {
  token: Token;
  glossaryItem: GlossaryItem | undefined;
  savedWords: SavedWords;
  open: boolean;
  onHover: (inside: boolean) => void;
  onToggle: () => void;
}

/** A word in the text. Hovering shows its card; a click or Enter keeps the card open. */
export const Word = ({ token, glossaryItem, savedWords, open, onHover, onToggle }: WordProps) => {
  const element = useRef<HTMLSpanElement>(null);
  const [alignRight, setAlignRight] = useState(false);

  const place = () => {
    const left = element.current?.getBoundingClientRect().left ?? 0;
    setAlignRight(left > window.innerWidth / 2);
  };
  const onKeyDown = (event: KeyboardEvent) => {
    if (event.key !== 'Enter' && event.key !== ' ') return;
    event.preventDefault(); // Space would scroll, or start the player
    place();
    onToggle();
  };

  return (
    <span
      ref={element}
      data-word-open={open || undefined}
      className={open ? `${styles.word} ${styles.open}` : styles.word}
      onMouseEnter={() => {
        place();
        onHover(true);
      }}
      onMouseLeave={() => onHover(false)}
    >
      <span
        role="button"
        tabIndex={0}
        aria-expanded={open}
        onClick={() => {
          place();
          onToggle();
        }}
        onKeyDown={onKeyDown}
      >
        <RubyText spans={token.ruby} />
      </span>
      {open && (
        <span
          className={alignRight ? `${styles.card} ${styles.alignRight}` : styles.card}
          lang="en"
          role="status"
        >
          <WordCard token={token} glossaryItem={glossaryItem} savedWords={savedWords} />
        </span>
      )}
    </span>
  );
};
