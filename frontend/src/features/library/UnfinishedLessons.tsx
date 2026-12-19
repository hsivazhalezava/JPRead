import { Link, useNavigate } from 'react-router';
import { post } from '../../api/client';
import { apiPaths } from '../../api/paths';
import {
  RunStatus,
  Source,
  type RunStarted,
  type UnfinishedLesson,
  type UnfinishedRun,
} from '../../api/types';
import { Button } from '../../components/Button';
import { Disclosure } from '../../components/Disclosure';
import { ErrorText } from '../../components/ErrorText';
import { useAction } from '../../hooks/useAction';
import { useGet } from '../../hooks/useGet';
import { useHasPassed } from '../../hooks/useHasPassed';
import { formatDate, formatDateTime, resumeLabel, sourceLabel } from '../../utils/format';
import { AppRoute, makingRoute } from '../../utils/routes';

const STATUS_NAMES: Record<UnfinishedRun['status'], string> = {
  [RunStatus.PAUSED_QUOTA]: 'Paused',
  [RunStatus.INTERRUPTED]: 'Interrupted',
  [RunStatus.FAILED]: 'Failed',
};

/** Runs of any day that stopped without a lesson. Nothing if there are none. */
export const UnfinishedLessons = () => {
  const { data, error } = useGet<UnfinishedLesson[]>(apiPaths.unfinishedRuns);
  const { busy, error: startError, run: act } = useAction();
  const navigate = useNavigate();
  if (error) return <ErrorText error={`Unfinished lessons: ${error}`} />;
  if (!data || data.length === 0) return null;

  const resume = (id: string) =>
    void act(async () => {
      await post<RunStarted>(apiPaths.runs, { resume_run_id: id });
      await navigate(AppRoute.TODAY); // Today shows the progress
    });

  return (
    <Disclosure summary={`Unfinished lessons (${data.length})`}>
      <p>A resumed lesson becomes the lesson of today. Failed ones are listed for two days.</p>
      <ErrorText error={startError} />
      <ul>
        {data.map((lesson) => (
          <UnfinishedItem key={lesson.run.id} lesson={lesson} disabled={busy} onResume={resume} />
        ))}
      </ul>
    </Disclosure>
  );
};

const kindOf = (run: UnfinishedRun): string => {
  return run.source === Source.TADOKU ? sourceLabel(Source.TADOKU) : run.target_level;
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
      {formatDate(run.lesson_date)}, {kindOf(run)}. <strong>{STATUS_NAMES[run.status]}</strong>
      <StatusDetail run={run} quotaBack={quotaBack} />{' '}
      {canContinue ? (
        <Button disabled={disabled || !quotaBack} onClick={() => onResume(run.id)}>
          {resumeLabel(run.status)}
        </Button>
      ) : (
        run.status !== RunStatus.FAILED &&
        'It was started in another LLM mode, so it cannot continue now.'
      )}{' '}
      <Link to={makingRoute(run.id)}>See how far it got</Link>
    </li>
  );
};

interface StatusDetailProps {
  run: UnfinishedRun;
  quotaBack: boolean;
}

const StatusDetail = ({ run, quotaBack }: StatusDetailProps) => {
  if (run.status === RunStatus.FAILED) return run.error && `: ${run.error}`;
  if (run.status !== RunStatus.PAUSED_QUOTA || quotaBack) return null;
  return (
    <>
      {' '}
      until <time dateTime={run.resets_at}>{formatDateTime(run.resets_at)}</time>
    </>
  );
};
