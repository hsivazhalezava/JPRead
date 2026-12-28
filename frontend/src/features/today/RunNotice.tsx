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
import { DateTime } from '../../components/DateTime';
import { useGet } from '../../hooks/useGet';
import { useHasPassed } from '../../hooks/useHasPassed';
import { euros, resumeLabel } from '../../utils/format';
import { currentNode, describeStop } from '../../utils/pipeline';
import { AppRoute, makingRoute } from '../../utils/routes';
import { mustWaitForReset } from '../../utils/runs';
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
  /** Error from when the run ended. Shown if the stored run has none. */
  errorReason: string | null;
  disabled: boolean;
  onStart: (request: RunRequest) => void;
}

/** A run that stopped without a lesson, and how to continue it. */
export const RunNotice = ({ run, errorReason, disabled, onStart }: RunNoticeProps) => {
  const { data: making } = useGet<Making>(apiPaths.making(run.id));
  const hasLimitReset = useHasPassed(run.resets_at);
  const failed = run.status === RunStatus.FAILED;
  const mustWait = mustWaitForReset(run.status, hasLimitReset);
  const mayRaise = run.status === RunStatus.PAUSED_SPENDING && !hasLimitReset;
  // Without an id, the server decides whether to continue the failed run or pick another article.
  const request = failed ? {} : { resume_run_id: run.id };
  const { headline, text } = explain(run, making && describeStop(making), hasLimitReset);
  const drafts = making?.drafts ?? [];
  return (
    <section aria-label="Unfinished lesson">
      <RunTitle run={run} title={TITLES[run.status]} article={making?.article ?? null} />
      <Card className={failed ? styles.failed : styles.paused}>
        <p className={styles.headline}>{headline}</p>
        <p>{text}</p>
        {run.status === RunStatus.PAUSED_QUOTA && <RequestsLeft key={String(hasLimitReset)} />}
        {mayRaise && <Spent />}
        {failed && (run.error ?? errorReason) && (
          <p className={styles.error}>{run.error ?? errorReason}</p>
        )}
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
          {/* A failed run may have ended after its last check, so none is marked as the one it stopped at. */}
          <DraftChecks
            drafts={drafts}
            currentNode={failed ? undefined : currentNode(making)}
            isRunStopped
          />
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

/** `where` is the step the run stopped at. Null if it is not known. */
const explain = (run: UnfinishedRun, where: string | null, hasLimitReset: boolean): Explanation => {
  const at = where ? ` at ${where}` : '';
  switch (run.status) {
    case RunStatus.PAUSED_QUOTA:
      return {
        headline: hasLimitReset ? (
          'The daily AI limit was reached. It has reset since.'
        ) : (
          <>
            The daily AI limit was reached. It resets at <DateTime iso={run.resets_at} />.
          </>
        ),
        text: run.resumable
          ? `Nothing resumes by itself. ${hasLimitReset ? 'Press' : 'After that, press'} Resume to go on.`
          : OTHER_MODELS,
      };
    case RunStatus.PAUSED_SPENDING:
      return {
        headline: `The monthly spending limit was reached.${hasLimitReset ? ' A new month has started since.' : ''}`,
        text: run.resumable
          ? `The lesson stopped${at}. ${hasLimitReset ? 'Press Resume to go on.' : 'Raise the limit in Settings, then press Resume to go on at once.'}`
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

/** Change its `key` to load the numbers again. */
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
