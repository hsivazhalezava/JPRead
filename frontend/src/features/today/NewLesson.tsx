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
import { Button } from '../../components/Button';
import { ErrorText } from '../../components/ErrorText';
import { useAction } from '../../hooks/useAction';
import { PasteSource } from '../paste/PasteSource';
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
  /** Whether everything a lesson from a source needs is there. */
  canMake: (source: string) => boolean;
  source: RunSource;
  onSourceChange: (source: RunSource) => void;
  onStarted: (run: Run) => void;
}

/** Starts a lesson, or continues the one that stopped. */
export const NewLesson = ({
  run,
  reason,
  hasLesson,
  canMake,
  source,
  onSourceChange,
  onStarted,
}: NewLessonProps) => {
  const { busy, error, run: act } = useAction();
  const canStart = (from: string) => !busy && canMake(from);
  const follow = async (id: string) => onStarted(await get<Run>(apiPaths.run(id)));
  const start = (request: RunRequest) =>
    void act(async () => {
      const { id } = await post<RunStarted>(apiPaths.runs, request);
      await follow(id);
    });

  const isPaste = source === Source.PASTE; // needs a text first, so it has its own buttons
  const sourceSelect = (
    <>
      <SourceSelect source={source} disabled={busy} onSourceChange={onSourceChange} />
      {isPaste && (
        <PasteSource
          disabled={!canStart(source)}
          onContinue={() => start({ new_run: true, source })}
          onStarted={follow}
        />
      )}
    </>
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
            offerNew={!isPaste}
            onStart={(request) => start(request.new_run ? { ...request, source } : request)}
          />
          {sourceSelect}
        </>
      ) : (
        <>
          {sourceSelect}
          {!isPaste && (
            <p>
              <Button
                variant={hasLesson ? 'secondary' : 'primary'}
                busy={busy}
                disabled={!canStart(source)}
                onClick={() => start(hasLesson ? { new_run: true, source } : { source })}
              >
                {hasLesson ? 'Make another lesson' : "Make today's lesson"}
              </Button>
            </p>
          )}
        </>
      )}
      {busy && <p role="status">Starting...</p>}
      <ErrorText error={error} />
    </>
  );
};
