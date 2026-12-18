import { useCallback, useEffect, useState } from 'react';
import { Link, useSearchParams } from 'react-router';
import { get, post } from '../../api/client';
import type {
  AppStatus,
  Run,
  RunRequest,
  RunSource,
  RunStarted,
  Today,
  UnfinishedRun,
} from '../../api/types';
import { RUN_SOURCES, Source } from '../../api/types';
import { LoadState } from '../../components/LoadState';
import { useAction } from '../../hooks/useAction';
import { useGet } from '../../hooks/useGet';
import { sourceLabel } from '../../utils/format';
import { LessonView } from '../lesson/LessonView';
import { RunNotice } from './RunNotice';
import { RunProgress } from './RunProgress';
import { SetupNotice } from './SetupNotice';

const SETUP_POLL_MS = 3000;

const isUnfinished = (run: Run): run is UnfinishedRun => {
  return run.status !== 'running' && run.status !== 'ready';
};

export const TodayPage = () => {
  const { data: today, error, reload, setData } = useGet<Today>('/lessons/today');
  const { data: status, error: statusError, reload: checkStatus } = useGet<AppStatus>('/status');
  const { busy, error: startError, run: act } = useAction();
  const [source, setSource] = useState<RunSource>(Source.WIKINEWS);
  const [endReason, setEndReason] = useState<string | null>(null);
  const [, setParams] = useSearchParams();

  // The server downloads these by itself after it starts.
  const downloading =
    status !== null &&
    (status.setup.state === 'idle' || status.setup.state === 'running') &&
    status.setup.missing.some((item) => item !== 'word_list');
  useEffect(() => {
    if (!downloading) return;
    const timer = window.setInterval(checkStatus, SETUP_POLL_MS);
    return () => window.clearInterval(timer);
  }, [downloading, checkStatus]);

  const onRunEnd = useCallback(
    (reason: string | null) => {
      setEndReason(reason);
      reload();
    },
    [reload],
  );
  if (!today) return <LoadState error={error} onRetry={reload} />;
  const start = (request: RunRequest) =>
    void act(async () => {
      const { id } = await post<RunStarted>('/runs', request);
      const started = await get<Run>(`/runs/${id}`);
      setEndReason(null);
      setData({ ...today, run: started });
      setParams({}, { replace: true }); // the new lesson opens at its first step
    });

  const { lesson, run } = today;
  // For adapted lessons. A Tadoku book needs neither the models nor the word data.
  const ready = status !== null && status.llm_ready && status.setup.missing.length === 0;
  const canStart = (from: string) => !busy && (from === Source.TADOKU || ready);
  const generating = run?.status === 'running' ? run : null;
  const unfinished = run && isUnfinished(run) ? run : null;
  // An earlier lesson of the day must not look like the one being made.
  const showLesson = lesson !== null && !generating && !unfinished;

  return (
    <>
      {!showLesson && <h1>Today&apos;s lesson</h1>}
      {error && <LoadState error={error} onRetry={reload} />}
      {statusError && <p role="alert">{statusError}</p>}
      {status && <SetupNotice status={status} onCheck={checkStatus} />}
      {generating && <RunProgress key={generating.id} run={generating} onEnd={onRunEnd} />}
      {unfinished && (
        <RunNotice
          run={unfinished}
          reason={endReason}
          disabled={!canStart(unfinished.source)}
          newDisabled={!canStart(source)}
          onStart={(request) => start(request.new_run ? { ...request, source } : request)}
        />
      )}
      {!generating && (
        <p>
          <label>
            Source of a new lesson{' '}
            <select
              value={source}
              disabled={busy}
              onChange={(event) => {
                const chosen = RUN_SOURCES.find((s) => s === event.target.value);
                if (chosen) setSource(chosen);
              }}
            >
              {RUN_SOURCES.map((s) => (
                <option key={s} value={s}>
                  {sourceLabel(s)}
                </option>
              ))}
            </select>
          </label>
        </p>
      )}
      {!generating && !unfinished && (
        <p>
          <button
            type="button"
            disabled={!canStart(source)}
            onClick={() => start(lesson ? { new_run: true, source } : { source })}
          >
            {lesson ? 'Make another lesson' : "Make today's lesson"}
          </button>
        </p>
      )}
      {busy && <p role="status">Starting...</p>}
      {startError && <p role="alert">{startError}</p>}
      {lesson && !showLesson && (
        <p>
          Earlier lesson today:{' '}
          <Link to={`/lessons/${lesson.id}`} lang="ja">
            {lesson.title}
          </Link>
        </p>
      )}
      {showLesson && (
        <LessonView
          key={lesson.id}
          lesson={lesson}
          onLessonChange={(changed) => setData({ ...today, lesson: changed })}
        />
      )}
    </>
  );
};
