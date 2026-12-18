import { Link } from 'react-router';
import type { RunRequest, UnfinishedRun } from '../../api/types';
import { useHasPassed } from '../../hooks/useHasPassed';
import { formatDateTime } from '../../utils/format';

interface RunNoticeProps {
  run: UnfinishedRun;
  /** Why it stopped, if the stored run does not say. */
  reason: string | null;
  disabled: boolean;
  /** For the new lesson, which can be from another source with other needs. */
  newDisabled: boolean;
  onStart: (request: RunRequest) => void;
}

/** A run that stopped without a lesson, and what can be done about it. */
export const RunNotice = ({ run, reason, disabled, newDisabled, onStart }: RunNoticeProps) => {
  const quotaBack = useHasPassed(run.resets_at);
  const error = run.error ?? reason;
  return (
    <section aria-label="Unfinished lesson">
      {run.status === 'paused_quota' && (
        <>
          <h2>The lesson is paused</h2>
          <p>
            Today&apos;s AI requests are used up. Nothing is lost: it continues from the same step.
          </p>
          <p>
            The limit resets at{' '}
            <time dateTime={run.resets_at}>{formatDateTime(run.resets_at)}</time>.
          </p>
        </>
      )}
      {run.status === 'interrupted' && (
        <>
          <h2>The lesson was interrupted</h2>
          <p>The app stopped while making it. Finished steps are kept.</p>
        </>
      )}
      {run.status === 'failed' && <h2>The lesson could not be made</h2>}
      {error && <p>{error}</p>}
      {run.resumable ? (
        <button
          type="button"
          disabled={disabled || !quotaBack}
          onClick={() => onStart(run.status === 'failed' ? {} : { resume_run_id: run.id })}
        >
          {run.status === 'failed' ? 'Try again' : 'Resume'}
        </button>
      ) : (
        <p>This one cannot be continued.</p>
      )}{' '}
      <button type="button" disabled={newDisabled} onClick={() => onStart({ new_run: true })}>
        Make a new lesson
      </button>
      <p>
        <Link to={`/runs/${run.id}`}>See how far it got</Link>
      </p>
    </section>
  );
};
