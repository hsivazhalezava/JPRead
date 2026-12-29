import { Link } from 'react-router';
import { RunStatus, Source, type Making } from '../../api/types';
import { ButtonLink } from '../../components/ButtonLink';
import { Chip, type ChipTone } from '../../components/Chip';
import { Notice } from '../../components/Notice';
import { count, formatDateTime, formatNumber, runSourceLabel, seconds } from '../../utils/format';
import { describeStop } from '../../utils/pipeline';
import { AppRoute, lessonRoute } from '../../utils/routes';
import { total, totalTokens } from './making';
import styles from './MakingHeader.module.css';

interface MakingHeaderProps {
  making: Making;
}

export const MakingHeader = ({ making }: MakingHeaderProps) => {
  const { run, lesson_id: lessonId } = making;
  const { tone, text } = resultOf(making);
  const about = [runSourceLabel(run.source), `started ${formatDateTime(run.started_at)}`];
  return (
    <header className={styles.header}>
      <div className={styles.meta}>
        {lessonId && <Link to={lessonRoute(lessonId)}>Back to the lesson</Link>}
        <span>{about.join(' · ')}</span>
        {/* This page does not follow the run. */}
        {run.status === RunStatus.RUNNING && <Link to={AppRoute.TODAY}>Follow it on Today</Link>}
      </div>
      <div className={styles.main}>
        <h1>How it was made</h1>
        <strong>
          <Chip tone={tone}>{text}</Chip>
        </strong>
        {run.is_remake && <Chip>Remake</Chip>}
        {run.source !== Source.TADOKU && <Stats making={making} />}
        {run.trace_url && (
          <ButtonLink to={run.trace_url} size="small" reloadDocument className={styles.trace}>
            Trace in Langfuse
          </ButtonLink>
        )}
      </div>
      <Stop making={making} />
    </header>
  );
};

interface Result {
  tone: ChipTone;
  text: string;
}

const lessonResult = ({ run, drafts }: Making): Result => {
  const used = drafts.find((draft) => draft.chosen);
  if (used?.grade?.passed === false) {
    return { tone: 'warn', text: '! Harder than requested: no draft passed every check' };
  }
  if (used) return { tone: 'ok', text: `✓ Lesson made from draft ${used.index}` };
  const unchanged = run.target_level === 'N1' && run.source !== Source.TADOKU;
  return { tone: 'ok', text: unchanged ? '✓ Lesson made from the original text' : '✓ Lesson made' };
};

const resultOf = (making: Making): Result => {
  switch (making.run.status) {
    case RunStatus.READY:
      return lessonResult(making);
    case RunStatus.RUNNING:
      return { tone: 'accent', text: '… Being made' };
    case RunStatus.PAUSED_QUOTA:
    case RunStatus.PAUSED_SPENDING:
      return { tone: 'warn', text: '■ Paused: no lesson yet' };
    case RunStatus.INTERRUPTED:
      return { tone: 'warn', text: '■ Interrupted: no lesson yet' };
    case RunStatus.FAILED:
      return { tone: 'bad', text: '■ Stopped: no lesson made' };
  }
};

const Stats = ({ making: { run, drafts, llm_calls: calls } }: MakingHeaderProps) => {
  return (
    <>
      <Chip>{count(drafts.length, 'draft')}</Chip>
      <Chip>{count(calls.length, 'request')}</Chip>
      {calls.length > 0 && (
        <>
          <Chip>{seconds(total(calls, 'duration_ms'))} in requests</Chip>
          <Chip>{formatNumber(totalTokens(calls))} tokens</Chip>
        </>
      )}
      {run.mode === 'lite' && <Chip tone="dashed">Lite: made with the cheaper model</Chip>}
    </>
  );
};

const REASONS = {
  [RunStatus.PAUSED_QUOTA]: 'the daily AI limit was reached',
  [RunStatus.PAUSED_SPENDING]: 'the monthly spending limit was reached',
  [RunStatus.INTERRUPTED]: 'the app was closed or restarted',
  [RunStatus.FAILED]: null, // the error says it
};

/** Why there is no lesson. Nothing for a run that is finished or goes on. */
const Stop = ({ making }: MakingHeaderProps) => {
  const { run, drafts } = making;
  if (run.status === RunStatus.READY || run.status === RunStatus.RUNNING) return null;
  const failed = run.status === RunStatus.FAILED;
  const where = describeStop(making);
  const reason = REASONS[run.status];
  return (
    <Notice tone={failed ? 'bad' : 'warn'} className={styles.stop}>
      <span>
        Stopped{where && ` at ${where}`}
        {reason && `: ${reason}`}. {failed ? 'No lesson was made.' : 'There is no lesson yet.'}
        {drafts.length > 0 && ' The drafts and checks so far are kept.'}
        {run.resumable && ` ${failed ? 'Try again' : 'Resume it'} from the Library.`}
      </span>
      {failed && run.error && <code>{run.error}</code>}
    </Notice>
  );
};
