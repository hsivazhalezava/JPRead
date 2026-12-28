import { Button } from '../../components/Button';
import { classNames } from '../../utils/classNames';
import styles from './LessonNotes.module.css';
import type { KnownNotes } from './useKnownGrammar';

interface KnownGrammarButtonProps {
  pattern: string;
  knownNotes: KnownNotes;
}

export const KnownGrammarButton = ({ pattern, knownNotes }: KnownGrammarButtonProps) => {
  const known = knownNotes.isKnown(pattern);
  const label = known ? 'Known' : 'I know this';
  return (
    <Button
      small
      className={classNames(styles.know, known && styles.known)}
      aria-label={`${label}: ${pattern}`}
      disabled={!knownNotes.isLoaded}
      onClick={() => knownNotes.toggle(pattern)}
    >
      <svg viewBox="0 0 24 24" aria-hidden="true">
        <path d="M4.5 12.5l5 5L19.5 7" />
      </svg>
      {label}
    </Button>
  );
};
