import { useState } from 'react';
import { Link, useSearchParams } from 'react-router';
import { apiPaths } from '../../api/paths';
import {
  RunStatus,
  Source,
  type AppStatus,
  type Lesson,
  type Run,
  type RunSource,
  type SetupItem,
  type Today,
} from '../../api/types';
import { ErrorText } from '../../components/ErrorText';
import { LoadState } from '../../components/LoadState';
import { useGet } from '../../hooks/useGet';
import { lessonRoute } from '../../utils/routes';
import { LessonView } from '../lesson/LessonView';
import { NewLesson } from './NewLesson';
import { RunProgress } from './RunProgress';
import { SetupNotice } from './SetupNotice';
import { useAppStatus } from './useAppStatus';

/** The archives of the other sources are not needed. */
const NOT_NEEDED: Partial<Record<string, SetupItem[]>> = {
  [Source.WIKINEWS]: ['scp'],
  [Source.SCP_JP]: ['wikinews'],
  [Source.PASTE]: ['wikinews', 'scp'],
};

/** A Tadoku book needs neither the models nor any of the data. */
const canMake = (status: AppStatus | null, source: string): boolean => {
  if (source === Source.TADOKU) return true;
  if (!status?.llm_ready) return false;
  return status.setup.missing.every((item) => NOT_NEEDED[source]?.includes(item));
};

export const TodayPage = () => {
  const { data: today, error, reload, setData } = useGet<Today>(apiPaths.today);
  const { data: status, error: statusError, reload: checkStatus } = useAppStatus();
  const [source, setSource] = useState<RunSource>(Source.WIKINEWS);
  const [endReason, setEndReason] = useState<string | null>(null);
  const [, setParams] = useSearchParams();
  if (!today) return <LoadState error={error} onRetry={reload} />;

  const onStarted = (run: Run) => {
    setEndReason(null);
    setData({ ...today, run });
    setParams({}, { replace: true }); // the new lesson opens at its first step
  };
  const onRunEnd = (reason: string | null) => {
    setEndReason(reason);
    reload();
  };
  const { lesson, run } = today;
  // An earlier lesson of the day must not look like the one being made.
  const isCurrent = run === null || run.status === RunStatus.READY;

  return (
    <>
      {!(lesson && isCurrent) && <h1>Today&apos;s lesson</h1>}
      {error && <LoadState error={error} onRetry={reload} />}
      <ErrorText error={statusError} />
      {status && <SetupNotice status={status} onCheck={checkStatus} />}
      {run?.status === RunStatus.RUNNING ? (
        <RunProgress key={run.id} run={run} onEnd={onRunEnd} />
      ) : (
        <NewLesson
          run={run}
          reason={endReason}
          hasLesson={lesson !== null}
          canMake={(from) => canMake(status, from)}
          source={source}
          onSourceChange={setSource}
          onStarted={onStarted}
        />
      )}
      {lesson && (
        <LessonOfDay
          lesson={lesson}
          isCurrent={isCurrent}
          onLessonChange={(changed) => setData({ ...today, lesson: changed })}
        />
      )}
    </>
  );
};

interface LessonOfDayProps {
  lesson: Lesson;
  isCurrent: boolean;
  onLessonChange: (lesson: Lesson) => void;
}

const LessonOfDay = ({ lesson, isCurrent, onLessonChange }: LessonOfDayProps) => {
  if (isCurrent) {
    return <LessonView key={lesson.id} lesson={lesson} onLessonChange={onLessonChange} />;
  }
  return (
    <p>
      Earlier lesson today:{' '}
      <Link to={lessonRoute(lesson.id)} lang="ja">
        {lesson.title}
      </Link>
    </p>
  );
};
