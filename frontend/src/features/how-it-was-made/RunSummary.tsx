import { RunStatus, type Run } from '../../api/types';
import { count, formatDateTime } from '../../utils/format';

const STATUS_NAMES: Record<RunStatus, string> = {
  [RunStatus.RUNNING]: 'in progress',
  [RunStatus.PAUSED_QUOTA]: 'paused until the daily limit resets',
  [RunStatus.FAILED]: 'failed',
  [RunStatus.READY]: 'finished',
  [RunStatus.INTERRUPTED]: 'interrupted',
};

interface RunSummaryProps {
  run: Run;
  /** Null for a book, which has no drafts and no target level. */
  draftCount: number | null;
}

export const RunSummary = ({ run, draftCount }: RunSummaryProps) => {
  return (
    <dl>
      <dt>Status</dt>
      <dd>
        {STATUS_NAMES[run.status]}
        {run.error && `: ${run.error}`}
      </dd>
      <dt>Started</dt>
      <dd>{formatDateTime(run.started_at)}</dd>
      {draftCount !== null && (
        <>
          <dt>Target level</dt>
          <dd>
            {run.target_level}
            {run.mode === 'dev' && ', in dev mode (every model step uses the cheaper model)'}
          </dd>
          <dt>Drafts</dt>
          <dd>{count(draftCount, 'draft')}</dd>
        </>
      )}
      {run.trace_url && (
        <>
          <dt>Trace</dt>
          <dd>
            <a href={run.trace_url}>View in Langfuse</a>
          </dd>
        </>
      )}
    </dl>
  );
};
