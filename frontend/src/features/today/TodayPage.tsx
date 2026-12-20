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
import { Page } from '../../components/Page';
import { useGet } from '../../hooks/useGet';
import { AppRoute, lessonRoute, NEW_LESSON_PARAM } from '../../utils/routes';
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
  const [params, setParams] = useSearchParams();
  if (!today) {
    return (
      <Page>
        <LoadState error={error} onRetry={reload} />
      </Page>
    );
  }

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

  if (lesson && isCurrent && !params.has(NEW_LESSON_PARAM)) {
    return (
      <LessonView
        key={lesson.id}
        lesson={lesson}
        onLessonChange={(changed) => setData({ ...today, lesson: changed })}
      />
    );
  }

  return (
    <Page>
      <h1>{lesson && isCurrent ? 'Make another lesson' : "Today's lesson"}</h1>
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
      {lesson && <EarlierLesson lesson={lesson} isCurrent={isCurrent} />}
    </Page>
  );
};

interface EarlierLessonProps {
  lesson: Lesson;
  isCurrent: boolean;
}

const EarlierLesson = ({ lesson, isCurrent }: EarlierLessonProps) => {
  return (
    <p>
      {isCurrent ? "Today's lesson stays in the Library" : 'Earlier lesson today'}:{' '}
      <Link to={isCurrent ? AppRoute.TODAY : lessonRoute(lesson.id)} lang="ja">
        {lesson.title}
      </Link>
    </p>
  );
};
