import { Link } from 'react-router';
import { RunStatus, type RunRequest, type UnfinishedRun } from '../../api/types';
import { Button } from '../../components/Button';
import { useHasPassed } from '../../hooks/useHasPassed';
import { formatDateTime, resumeLabel } from '../../utils/format';
import { makingRoute } from '../../utils/routes';

interface RunNoticeProps {
  run: UnfinishedRun;
  /** Why it stopped, if the stored run does not say. */
  reason: string | null;
  disabled: boolean;
  /** For the new lesson, which can be from another source with other needs. */
  newDisabled: boolean;
  /** False if the chosen source starts its lessons elsewhere. */
  offerNew?: boolean;
  onStart: (request: RunRequest) => void;
}

/** A run that stopped without a lesson, and what can be done about it. */
export const RunNotice = ({
  run,
  reason,
  disabled,
  newDisabled,
  offerNew = true,
  onStart,
}: RunNoticeProps) => {
  const quotaBack = useHasPassed(run.resets_at);
  const error = run.error ?? reason;
  const retry = run.status === RunStatus.FAILED ? {} : { resume_run_id: run.id };
  return (
    <section aria-label="Unfinished lesson">
      <WhatHappened run={run} />
      {error && <p>{error}</p>}
      {run.resumable ? (
        <Button variant="primary" disabled={disabled || !quotaBack} onClick={() => onStart(retry)}>
          {resumeLabel(run.status)}
        </Button>
      ) : (
        <p>This one cannot be continued.</p>
      )}{' '}
      {offerNew && (
        <Button disabled={newDisabled} onClick={() => onStart({ new_run: true })}>
          Make a new lesson
        </Button>
      )}
      <p>
        <Link to={makingRoute(run.id)}>See how far it got</Link>
      </p>
    </section>
  );
};

const WhatHappened = ({ run }: Pick<RunNoticeProps, 'run'>) => {
  switch (run.status) {
    case RunStatus.PAUSED_QUOTA:
      return (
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
      );
    case RunStatus.INTERRUPTED:
      return (
        <>
          <h2>The lesson was interrupted</h2>
          <p>The app stopped while making it. Finished steps are kept.</p>
        </>
      );
    case RunStatus.FAILED:
      return <h2>The lesson could not be made</h2>;
  }
};
