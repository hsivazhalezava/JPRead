import { Link, useNavigate } from 'react-router';
import { post } from '../../api/client';
import type { RunStarted, UnfinishedLesson, UnfinishedRun } from '../../api/types';
import { Source } from '../../api/types';
import { useAction } from '../../hooks/useAction';
import { useGet } from '../../hooks/useGet';
import { useHasPassed } from '../../hooks/useHasPassed';
import { formatDate, formatDateTime } from '../../utils/format';

const STATUS_NAMES: Record<UnfinishedRun['status'], string> = {
  paused_quota: 'Paused',
  interrupted: 'Interrupted',
  failed: 'Failed',
};

/** Runs of any day that stopped without a lesson. Nothing if there are none. */
export const UnfinishedLessons = () => {
  const { data, error } = useGet<UnfinishedLesson[]>('/runs/unfinished');
  const { busy, error: startError, run: act } = useAction();
  const navigate = useNavigate();
  if (error) return <p role="alert">Unfinished lessons: {error}</p>;
  if (!data || data.length === 0) return null;

  const resume = (id: string) =>
    void act(async () => {
      await post<RunStarted>('/runs', { resume_run_id: id });
      await navigate('/'); // Today shows the progress
    });

  return (
    <details>
      <summary>Unfinished lessons ({data.length})</summary>
      <p>A resumed lesson becomes the lesson of today. Failed ones are listed for two days.</p>
      {startError && <p role="alert">{startError}</p>}
      <ul>
        {data.map((lesson) => (
          <UnfinishedItem key={lesson.run.id} lesson={lesson} disabled={busy} onResume={resume} />
        ))}
      </ul>
    </details>
  );
};

interface UnfinishedItemProps {
  lesson: UnfinishedLesson;
  disabled: boolean;
  onResume: (id: string) => void;
}

const UnfinishedItem = ({ lesson, disabled, onResume }: UnfinishedItemProps) => {
  const { run, title, can_continue: canContinue } = lesson;
  const quotaBack = useHasPassed(run.resets_at);
  return (
    <li>
      {title ? <span lang="ja">{title}</span> : 'No article picked yet'},{' '}
      {formatDate(run.lesson_date)}, {run.source === Source.TADOKU ? 'Tadoku' : run.target_level}.{' '}
      <strong>{STATUS_NAMES[run.status]}</strong>
      {run.status === 'paused_quota' && !quotaBack && (
        <>
          {' '}
          until <time dateTime={run.resets_at}>{formatDateTime(run.resets_at)}</time>
        </>
      )}
      {run.status === 'failed' && run.error && `: ${run.error}`}{' '}
      {canContinue && (
        <button type="button" disabled={disabled || !quotaBack} onClick={() => onResume(run.id)}>
          {run.status === 'failed' ? 'Try again' : 'Resume'}
        </button>
      )}
      {!canContinue &&
        run.status !== 'failed' &&
        'It was started in another LLM mode, so it cannot continue now.'}{' '}
      <Link to={`/runs/${run.id}`}>See how far it got</Link>
    </li>
  );
};
