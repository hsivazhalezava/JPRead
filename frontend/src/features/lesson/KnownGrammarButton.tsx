import { Button } from '../../components/Button';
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
      variant={known ? 'primary' : 'secondary'}
      small
      className={styles.know}
      aria-label={`${label}: ${pattern}`}
      disabled={!knownNotes.ready}
      onClick={() => knownNotes.toggle(pattern)}
    >
      {label}
    </Button>
  );
};
