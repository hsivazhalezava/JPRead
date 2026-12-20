import { useState } from 'react';
import { apiPaths } from '../../api/paths';
import type { NextPasted } from '../../api/types';
import { Button } from '../../components/Button';
import { Card } from '../../components/Card';
import { LoadState } from '../../components/LoadState';
import { useGet } from '../../hooks/useGet';
import { PasteForm } from './PasteForm';
import styles from './PasteForm.module.css';

interface PasteSourceProps {
  disabled: boolean;
  /** Make a lesson from the pasted text that is waiting. */
  onContinue: () => void;
  onStarted: (runId: string) => Promise<void>;
}

/** Where a lesson from a pasted text starts: with the text that is waiting, or with a new one. */
export const PasteSource = ({ disabled, onContinue, onStarted }: PasteSourceProps) => {
  const { data: waiting, error, loading, reload } = useGet<NextPasted | null>(apiPaths.paste);
  const [pasteNew, setPasteNew] = useState(false);
  if (loading) return <LoadState error={null} onRetry={reload} />;

  if (waiting && !pasteNew) {
    const { title, part, parts_total: parts } = waiting;
    return (
      <Card>
        <h2>A pasted text is waiting</h2>
        <p lang="ja" className={styles.waiting}>
          {title}
        </p>
        {parts !== null && parts > 1 && (
          <p>
            Part {part} of {parts}
          </p>
        )}
        <div className={styles.actions}>
          <Button variant="primary" disabled={disabled} onClick={onContinue}>
            Make a lesson from this text
          </Button>
          <Button onClick={() => setPasteNew(true)}>Paste a different text</Button>
        </div>
      </Card>
    );
  }
  return (
    <>
      {error && <LoadState error={error} onRetry={reload} />}
      <Card>
        <PasteForm
          disabled={disabled}
          onStarted={onStarted}
          {...(waiting && { onCancel: () => setPasteNew(false) })}
        />
      </Card>
    </>
  );
};
