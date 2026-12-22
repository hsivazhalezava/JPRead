import { Link } from 'react-router';
import { RunStatus, Source, type Making, type Run } from '../../api/types';
import { ButtonLink } from '../../components/ButtonLink';
import { Chip } from '../../components/Chip';
import { Notice } from '../../components/Notice';
import { count, formatDateTime, runSourceLabel, seconds } from '../../utils/format';
import { AppRoute, lessonRoute } from '../../utils/routes';
import { total } from './making';
import styles from './MakingHeader.module.css';

interface MakingHeaderProps {
  making: Making;
}

const summaryOf = ({ source, target_level }: Run): string => {
  if (source === Source.TADOKU) {
    return 'A Tadoku book is shown unmodified, so no language model was used.';
  }
  if (target_level === 'N1') {
    return 'At N1 the original text is used as it is, so there are no drafts. It only gets a translation, furigana and audio.';
  }
  return `A model rewrites the text for ${target_level}. Code and other models then check each draft for facts, level and meaning. A draft that fails a check goes back to be rewritten, with the exact problems.`;
};

export const MakingHeader = ({ making }: MakingHeaderProps) => {
  const { run, lesson_id: lessonId, drafts, llm_calls: calls } = making;
  const isBook = run.source === Source.TADOKU;
  const about = [runSourceLabel(run.source), `started ${formatDateTime(run.started_at)}`];
  return (
    <header className={styles.header}>
      <div className={styles.meta}>
        {lessonId && <Link to={lessonRoute(lessonId)}>Back to the lesson</Link>}
        <span>{about.join(' · ')}</span>
      </div>
      <div className={styles.main}>
        <div>
          <h1>How it was made</h1>
          <p className={styles.summary}>{summaryOf(run)}</p>
        </div>
        <div className={styles.stats}>
          {run.mode === 'lite' && !isBook && (
            <Chip tone="dashed">lite: every model step uses the cheaper model</Chip>
          )}
          {!isBook && (
            <>
              <Chip>{count(drafts.length, 'draft')}</Chip>
              <Chip>{count(calls.length, 'request')}</Chip>
              {calls.length > 0 && <Chip>{seconds(total(calls, 'duration_ms'))} in requests</Chip>}
            </>
          )}
          {run.trace_url && (
            <ButtonLink to={run.trace_url} small reloadDocument>
              View in Langfuse
            </ButtonLink>
          )}
        </div>
      </div>
      <RunState run={run} />
    </header>
  );
};

interface RunStateProps {
  run: Run;
}

/** Why there is no lesson. Nothing for a finished run. */
const RunState = ({ run }: RunStateProps) => {
  switch (run.status) {
    case RunStatus.READY:
      return null;
    case RunStatus.RUNNING:
      return (
        <Notice>
          This lesson is still being made. This page shows the steps so far, and{' '}
          <Link to={AppRoute.TODAY}>Today</Link> follows it.
        </Notice>
      );
    case RunStatus.PAUSED_QUOTA:
      return (
        <Notice tone="warn">
          <strong>Paused.</strong> The daily AI limit was reached. There is no lesson from this run
          yet.
        </Notice>
      );
    case RunStatus.PAUSED_SPENDING:
      return (
        <Notice tone="warn">
          <strong>Paused.</strong> The monthly spending limit was reached. There is no lesson from
          this run yet.
        </Notice>
      );
    case RunStatus.INTERRUPTED:
      return (
        <Notice tone="warn">
          <strong>Interrupted.</strong> The app stopped while making it. There is no lesson from
          this run yet.
        </Notice>
      );
    case RunStatus.FAILED:
      return (
        <Notice tone="bad">
          <strong>✗ Stopped.</strong> There is no lesson from this run. {run.error}
        </Notice>
      );
  }
};
