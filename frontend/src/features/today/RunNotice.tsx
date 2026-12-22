import { Link } from 'react-router';
import { apiPaths } from '../../api/paths';
import {
  RunStatus,
  type Making,
  type RunRequest,
  type Settings,
  type UnfinishedRun,
} from '../../api/types';
import { Button } from '../../components/Button';
import { Card } from '../../components/Card';
import { useGet } from '../../hooks/useGet';
import { useHasPassed } from '../../hooks/useHasPassed';
import { formatDateTime, resumeLabel } from '../../utils/format';
import { AppRoute, makingRoute } from '../../utils/routes';
import { DraftChecks } from './DraftChecks';
import { RunTitle } from './RunTitle';
import styles from './Today.module.css';

const TITLES: Record<UnfinishedRun['status'], string> = {
  [RunStatus.PAUSED_QUOTA]: 'The lesson is paused',
  [RunStatus.PAUSED_SPENDING]: 'The lesson is paused',
  [RunStatus.INTERRUPTED]: 'The lesson was interrupted',
  [RunStatus.FAILED]: 'The lesson could not be made',
};

interface RunNoticeProps {
  run: UnfinishedRun;
  /** Why it stopped, if the stored run does not say. */
  reason: string | null;
  disabled: boolean;
  onStart: (request: RunRequest) => void;
}

/** A run that stopped without a lesson, and how to continue it. */
export const RunNotice = ({ run, reason, disabled, onStart }: RunNoticeProps) => {
  const { data: making } = useGet<Making>(apiPaths.making(run.id));
  const quotaBack = useHasPassed(run.resets_at);
  const error = run.error ?? reason;
  const retry = run.status === RunStatus.FAILED ? {} : { resume_run_id: run.id };
  const drafts = making?.drafts ?? [];
  return (
    <section aria-label="Unfinished lesson">
      <RunTitle run={run} title={TITLES[run.status]} article={making?.article ?? null} />
      <Card>
        <WhatHappened run={run} quotaBack={quotaBack} />
        {error && <p className={styles.error}>{error}</p>}
        {run.resumable ? (
          <Button
            variant="primary"
            disabled={disabled || !(quotaBack || run.status === RunStatus.PAUSED_SPENDING)}
            onClick={() => onStart(retry)}
          >
            {resumeLabel(run.status)}
          </Button>
        ) : (
          <p>
            <strong>This one cannot be continued.</strong>{' '}
            {run.status !== RunStatus.FAILED && 'It was started with other AI models.'}
          </p>
        )}
      </Card>
      {drafts.length > 0 && <DraftChecks drafts={drafts} />}
      <p>
        <Link to={makingRoute(run.id)}>See how far it got</Link>
      </p>
    </section>
  );
};

interface WhatHappenedProps {
  run: UnfinishedRun;
  quotaBack: boolean;
}

const WhatHappened = ({ run, quotaBack }: WhatHappenedProps) => {
  switch (run.status) {
    case RunStatus.PAUSED_QUOTA:
      return (
        <>
          <p>
            <strong>
              The daily AI limit was reached.{' '}
              {quotaBack ? (
                'It has reset since.'
              ) : (
                <>
                  It resets at <time dateTime={run.resets_at}>{formatDateTime(run.resets_at)}</time>
                  .
                </>
              )}
            </strong>
          </p>
          {run.resumable && (
            <p>
              Nothing resumes by itself. {quotaBack ? 'Press' : 'After that, press'} Resume to go
              on.
            </p>
          )}
          <RequestsLeft key={String(quotaBack)} />
        </>
      );
    case RunStatus.PAUSED_SPENDING:
      return (
        <>
          <p>
            <strong>
              The monthly spending limit was reached.{' '}
              {quotaBack ? (
                'A new month has started since.'
              ) : (
                <>
                  It starts again at{' '}
                  <time dateTime={run.resets_at}>{formatDateTime(run.resets_at)}</time>.
                </>
              )}
            </strong>
          </p>
          {run.resumable && !quotaBack && (
            <p>
              To go on now, raise the limit in <Link to={AppRoute.SETTINGS}>Settings</Link> and
              press Resume.
            </p>
          )}
        </>
      );
    case RunStatus.INTERRUPTED:
      return <p>The app stopped while making it. Finished steps are kept.</p>;
    case RunStatus.FAILED:
      return run.resumable ? (
        <p>This can happen when a service is down or busy. It is usually not about the article.</p>
      ) : null;
  }
};

/** Give it a new key to count again. */
const RequestsLeft = () => {
  const { data } = useGet<Settings>(apiPaths.settings);
  const used = data?.budget.filter((b) => b.steps.length > 0) ?? [];
  if (used.length === 0) return null;
  return (
    <ul className={styles.budget} aria-label="AI requests left today">
      {used.map((b) => (
        <li key={b.model}>
          {b.model}: {b.remaining} of {b.limit} requests left
        </li>
      ))}
    </ul>
  );
};
