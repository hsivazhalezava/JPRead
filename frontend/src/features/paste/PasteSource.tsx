import { apiPaths } from '../../api/paths';
import type { NextPasted } from '../../api/types';
import { Button } from '../../components/Button';
import { ErrorText } from '../../components/ErrorText';
import { useGet } from '../../hooks/useGet';
import { PasteForm } from './PasteForm';

interface PasteSourceProps {
  disabled: boolean;
  /** Make a lesson from the pasted text that is waiting. */
  onContinue: () => void;
  onStarted: (runId: string) => Promise<void>;
}

/** Where a lesson from a pasted text starts: with the text that is waiting, or with a new one. */
export const PasteSource = ({ disabled, onContinue, onStarted }: PasteSourceProps) => {
  const { data: waiting, error } = useGet<NextPasted | null>(apiPaths.paste);
  return (
    <>
      <ErrorText error={error} />
      {waiting && (
        <p>
          <span lang="ja">{waiting.title}</span>
          {waiting.parts_total !== null &&
            waiting.parts_total > 1 &&
            `, part ${waiting.part} of ${waiting.parts_total},`}{' '}
          is waiting.{' '}
          <Button disabled={disabled} onClick={onContinue}>
            Make its lesson
          </Button>
        </p>
      )}
      <PasteForm disabled={disabled} onStarted={onStarted} />
    </>
  );
};
