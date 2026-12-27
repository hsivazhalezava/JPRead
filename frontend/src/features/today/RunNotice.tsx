import type { ReactNode } from 'react';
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
import { ButtonLink } from '../../components/ButtonLink';
import { Card } from '../../components/Card';
import { useGet } from '../../hooks/useGet';
import { useHasPassed } from '../../hooks/useHasPassed';
import { euros, formatDateTime, resumeLabel } from '../../utils/format';
import { currentNode } from '../../utils/pipeline';
import { AppRoute, makingRoute } from '../../utils/routes';
import { DraftChecks } from './DraftChecks';
import { describeStop } from './runPosition';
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
  const limitBack = useHasPassed(run.resets_at);
  const failed = run.status === RunStatus.FAILED;
  const mustWait = run.status === RunStatus.PAUSED_QUOTA && !limitBack;
  const mayRaise = run.status === RunStatus.PAUSED_SPENDING && !limitBack;
  // The server decides whether a failed run goes on, or another article is picked.
  const request = failed ? {} : { resume_run_id: run.id };
  const { headline, text } = explain(run, making && describeStop(making), limitBack);
  const drafts = making?.drafts ?? [];
  return (
    <section aria-label="Unfinished lesson">
      <RunTitle run={run} title={TITLES[run.status]} article={making?.article ?? null} />
      <Card className={failed ? styles.failed : styles.paused}>
        <p className={styles.headline}>{headline}</p>
        <p>{text}</p>
        {run.status === RunStatus.PAUSED_QUOTA && <RequestsLeft key={String(limitBack)} />}
        {mayRaise && <Spent />}
        {failed && (run.error ?? reason) && <p className={styles.error}>{run.error ?? reason}</p>}
        {run.resumable && (
          <div className={styles.actions}>
            <Button
              variant="primary"
              disabled={disabled || mustWait}
              onClick={() => onStart(request)}
            >
              {resumeLabel(run.status)}
            </Button>
            {mayRaise && (
              <ButtonLink to={AppRoute.SETTINGS}>Raise the limit in Settings</ButtonLink>
            )}
            {mustWait && <span className={styles.hint}>Resume works again after the reset.</span>}
          </div>
        )}
      </Card>
      {making && drafts.length > 0 && (
        <>
          <h2>{failed ? 'Drafts so far' : 'Where it stopped'}</h2>
          {/* A failed run may have ended after its last check, so no check is marked. */}
          <DraftChecks drafts={drafts} at={failed ? undefined : currentNode(making)} stopped />
        </>
      )}
      <p>
        <Link to={makingRoute(run.id)}>See how far it got</Link>
      </p>
    </section>
  );
};

const OTHER_MODELS =
  'It was started with other AI models, so it cannot continue now. You can make a new one instead.';

interface Explanation {
  headline: ReactNode;
  text: string;
}

/** What happened, and what comes next. `where` is null until it is known. */
const explain = (run: UnfinishedRun, where: string | null, limitBack: boolean): Explanation => {
  const at = where ? ` at ${where}` : '';
  switch (run.status) {
    case RunStatus.PAUSED_QUOTA:
      return {
        headline: limitBack ? (
          'The daily AI limit was reached. It has reset since.'
        ) : (
          <>
            The daily AI limit was reached. It resets at{' '}
            <time dateTime={run.resets_at}>{formatDateTime(run.resets_at)}</time>.
          </>
        ),
        text: run.resumable
          ? `Nothing resumes by itself. ${limitBack ? 'Press' : 'After that, press'} Resume to go on.`
          : OTHER_MODELS,
      };
    case RunStatus.PAUSED_SPENDING:
      return {
        headline: `The monthly spending limit was reached.${limitBack ? ' A new month has started since.' : ''}`,
        text: run.resumable
          ? `The lesson stopped${at}. ${limitBack ? 'Press Resume to go on.' : 'Raise the limit in Settings, then press Resume to go on at once.'}`
          : OTHER_MODELS,
      };
    case RunStatus.INTERRUPTED:
      return {
        headline: `Making the lesson stopped${at}.`,
        text: run.resumable
          ? 'The app was closed or restarted. Finished steps are kept. Resume goes on where it stopped.'
          : OTHER_MODELS,
      };
    case RunStatus.FAILED:
      return run.resumable
        ? {
            headline: `Making the lesson failed${at}.`,
            text: 'Finished steps are kept. Try again goes on from there, or picks another article if this one was the problem. If a service is busy, try again later.',
          }
        : { headline: 'This lesson cannot be continued.', text: 'You can make a new one instead.' };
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

const Spent = () => {
  const { data } = useGet<Settings>(apiPaths.settings);
  if (!data) return null;
  const { spent, limit } = data.spending;
  return (
    <p className={styles.budget}>
      Spent this month: {euros(spent)} of {euros(limit)}
    </p>
  );
};
