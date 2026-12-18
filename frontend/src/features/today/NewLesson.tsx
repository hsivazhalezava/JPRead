import { get, post } from '../../api/client';
import { apiPaths } from '../../api/paths';
import {
  RunStatus,
  Source,
  type Run,
  type RunRequest,
  type RunSource,
  type RunStarted,
  type UnfinishedRun,
} from '../../api/types';
import { ErrorText } from '../../components/ErrorText';
import { useAction } from '../../hooks/useAction';
import { RunNotice } from './RunNotice';
import { SourceSelect } from './SourceSelect';

const isUnfinished = (run: Run | null): run is UnfinishedRun => {
  return run !== null && run.status !== RunStatus.RUNNING && run.status !== RunStatus.READY;
};

interface NewLessonProps {
  /** The last run of the day. */
  run: Run | null;
  /** Why it stopped, if the stored run does not say. */
  reason: string | null;
  hasLesson: boolean;
  /** Whether adapted lessons can be made. A Tadoku book needs neither the models nor the word data. */
  ready: boolean;
  source: RunSource;
  onSourceChange: (source: RunSource) => void;
  onStarted: (run: Run) => void;
}

/** Starts a lesson, or continues the one that stopped. */
export const NewLesson = ({
  run,
  reason,
  hasLesson,
  ready,
  source,
  onSourceChange,
  onStarted,
}: NewLessonProps) => {
  const { busy, error, run: act } = useAction();
  const canStart = (from: string) => !busy && (from === Source.TADOKU || ready);
  const start = (request: RunRequest) =>
    void act(async () => {
      const { id } = await post<RunStarted>(apiPaths.runs, request);
      onStarted(await get<Run>(apiPaths.run(id)));
    });

  const sourceSelect = (
    <p>
      <SourceSelect source={source} disabled={busy} onSourceChange={onSourceChange} />
    </p>
  );
  return (
    <>
      {isUnfinished(run) ? (
        <>
          <RunNotice
            run={run}
            reason={reason}
            disabled={!canStart(run.source)}
            newDisabled={!canStart(source)}
            onStart={(request) => start(request.new_run ? { ...request, source } : request)}
          />
          {sourceSelect}
        </>
      ) : (
        <>
          {sourceSelect}
          <p>
            <button
              type="button"
              disabled={!canStart(source)}
              onClick={() => start(hasLesson ? { new_run: true, source } : { source })}
            >
              {hasLesson ? 'Make another lesson' : "Make today's lesson"}
            </button>
          </p>
        </>
      )}
      {busy && <p role="status">Starting...</p>}
      <ErrorText error={error} />
    </>
  );
};
