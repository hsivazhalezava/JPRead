import { useState } from 'react';
import { Link, useNavigate, useSearchParams } from 'react-router';
import { get } from '../../api/client';
import { apiPaths } from '../../api/paths';
import {
  RunStatus,
  Source,
  type Lesson,
  type Run,
  type RunSource,
  type Today,
} from '../../api/types';
import { ErrorText } from '../../components/ErrorText';
import { LoadState } from '../../components/LoadState';
import { Page } from '../../components/Page';
import { useGet } from '../../hooks/useGet';
import { classNames } from '../../utils/classNames';
import { lessonRoute, NEW_LESSON_PARAM, stoppedLessonsRoute } from '../../utils/routes';
import { LessonView } from '../lesson/LessonView';
import { NewLesson } from './NewLesson';
import { RunProgress } from './RunProgress';
import styles from './Today.module.css';
import { useAppStatus } from './useAppStatus';
import type { OnRunEnd } from './useRunEvents';

export const TodayPage = () => {
  const { data: today, error, reload, setData } = useGet<Today>(apiPaths.today);
  const { data: status, error: statusError, reload: checkStatus } = useAppStatus();
  const [source, setSource] = useState<RunSource>(Source.WIKINEWS);
  const [errorReason, setErrorReason] = useState<string | null>(null);
  const [params, setParams] = useSearchParams();
  const navigate = useNavigate();
  if (!today) {
    return (
      <Page>
        <LoadState error={error} onRetry={reload} />
      </Page>
    );
  }

  const onStarted = (run: Run) => {
    setErrorReason(null);
    setData({ ...today, run });
    setParams({}, { replace: true }); // the new lesson opens at its first step
  };
  const onRunEnd: OnRunEnd = (error, status) => {
    // A remake that stopped is listed only in the Library, with the reason.
    if (today.run?.is_remake && status !== RunStatus.READY) {
      void navigate(stoppedLessonsRoute);
      return;
    }
    setErrorReason(error);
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
        onRemakeStarted={async (id) => onStarted(await get<Run>(apiPaths.run(id)))}
      />
    );
  }

  const isRunning = run?.status === RunStatus.RUNNING;
  return (
    <div className={classNames(styles.screen, isRunning && styles.fixed)}>
      {error && <LoadState error={error} onRetry={reload} />}
      <ErrorText error={statusError} />
      {isRunning ? (
        <RunProgress key={run.id} run={run} onEnd={onRunEnd} />
      ) : (
        <NewLesson
          today={today}
          errorReason={errorReason}
          status={status}
          onCheckStatus={checkStatus}
          source={source}
          onSourceChange={setSource}
          onStarted={onStarted}
        />
      )}
      {lesson && !isCurrent && <EarlierLesson lesson={lesson} />}
    </div>
  );
};

interface EarlierLessonProps {
  lesson: Lesson;
}

const EarlierLesson = ({ lesson }: EarlierLessonProps) => {
  return (
    <p>
      Earlier lesson today:{' '}
      <Link to={lessonRoute(lesson.id)} lang="ja">
        {lesson.title}
      </Link>
    </p>
  );
};
