import type { ReactNode } from 'react';
import { classNames } from '../../utils/classNames';
import type { WordList, WordLists } from './useWordLists';
import styles from './WordToggles.module.css';

interface WordTogglesProps {
  word: string;
  reading: string;
  /** Offer "I know this". It makes a difference only for words that count as hard. */
  canKnow: boolean;
  wordLists: WordLists;
}

export const WordToggles = ({ word, reading, canKnow, wordLists }: WordTogglesProps) => {
  return (
    <span className={styles.toggles}>
      <Toggle word={word} reading={reading} list={wordLists.saved} off="Save word" on="Saved">
        <path d="M6 3h12v18l-6-4.5L6 21z" />
      </Toggle>
      {canKnow && (
        <Toggle
          word={word}
          reading={reading}
          list={wordLists.known}
          off="I know this"
          on="Known"
          className={styles.known}
        >
          <path d="M4.5 12.5l5 5L19.5 7" />
        </Toggle>
      )}
    </span>
  );
};

interface ToggleProps {
  word: string;
  reading: string;
  list: WordList;
  /** Its name while the word is not in the list. */
  off: string;
  /** Its name while the word is in the list. */
  on: string;
  className?: string | undefined;
  /** Path of the icon. */
  children: ReactNode;
}

const Toggle = ({ word, reading, list, off, on, className, children }: ToggleProps) => {
  const isOn = list.has(word, reading);
  const label = isOn ? on : off;
  return (
    <button
      type="button"
      aria-label={`${label}: ${word}`}
      title={label}
      disabled={!list.ready}
      aria-disabled={list.busy || undefined} // disabled would lose the keyboard focus
      className={classNames(styles.toggle, className, isOn && styles.on)}
      onClick={() => list.toggle(word, reading)}
    >
      <svg viewBox="0 0 24 24" aria-hidden="true">
        {children}
      </svg>
    </button>
  );
};
