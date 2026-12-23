import { useEffect, useRef } from 'react';
import { Button } from '../../components/Button';
import { Notice } from '../../components/Notice';

interface RemovedNoticeProps {
  /** What was removed, in Japanese. Null if nothing was. */
  name: string | null;
  busy: boolean;
  onUndo: () => void;
}

export const RemovedNotice = ({ name, busy, onUndo }: RemovedNoticeProps) => {
  const undo = useRef<HTMLButtonElement>(null);
  // The pressed button is gone with its row. Not before busy ends: Undo is disabled until then.
  useEffect(() => {
    if (name !== null && !busy) undo.current?.focus();
  }, [name, busy]);
  return (
    // Always there, so that a screen reader notices the message.
    <div role="status">
      {name !== null && (
        <Notice>
          Removed <span lang="ja">{name}</span>.{' '}
          <Button ref={undo} variant="link" busy={busy} onClick={onUndo}>
            Undo
          </Button>
        </Notice>
      )}
    </div>
  );
};
