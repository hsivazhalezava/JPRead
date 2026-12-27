import type { NextPasted } from '../../api/types';
import { Button } from '../../components/Button';
import { Card } from '../../components/Card';
import styles from './PasteForm.module.css';

interface WaitingTextProps {
  text: NextPasted;
  /** The waiting text stays, and comes after the new one. */
  onPasteNew: () => void;
}

/** A pasted text without a lesson, or with parts left. */
export const WaitingText = ({ text, onPasteNew }: WaitingTextProps) => {
  const { title, part, parts_total: parts } = text;
  return (
    <Card>
      <h2>A pasted text is waiting</h2>
      <p className={styles.waiting}>
        <strong lang="ja">{title}</strong>
        {parts !== null && parts > 1 && (
          <span>
            Part {part} of {parts}
          </span>
        )}
      </p>
      {part > 1 && (
        <p className={styles.hint}>
          The text was long, so it was split.{' '}
          {part === 2 ? 'Part 1 is already a lesson.' : `Parts 1 to ${part - 1} came before.`} This
          makes the next part.
        </p>
      )}
      <Button variant="link" onClick={onPasteNew}>
        Paste a different text
      </Button>
    </Card>
  );
};
