import { useState, type ReactNode } from 'react';
import { Link } from 'react-router';
import { get, post } from '../../api/client';
import { apiPaths } from '../../api/paths';
import {
  RunStatus,
  Source,
  type AppStatus,
  type NextPasted,
  type Run,
  type RunRequest,
  type RunSource,
  type RunStarted,
  type Settings,
  type Today,
  type UnfinishedRun,
} from '../../api/types';
import { Button } from '../../components/Button';
import { Card } from '../../components/Card';
import { ErrorText } from '../../components/ErrorText';
import { LoadState } from '../../components/LoadState';
import { useAction } from '../../hooks/useAction';
import { useGet } from '../../hooks/useGet';
import { AppRoute } from '../../utils/routes';
import { PasteForm } from '../paste/PasteForm';
import { usePasteForm } from '../paste/usePasteForm';
import { WaitingText } from '../paste/WaitingText';
import { RunNotice } from './RunNotice';
import { canMake } from './setup';
import { SetupList } from './SetupList';
import { SourceSelect } from './SourceSelect';
import { StartIntro } from './StartIntro';
import styles from './Today.module.css';
import { WhatNext } from './WhatNext';

const isUnfinished = (run: Run | null): run is UnfinishedRun => {
  return run !== null && run.status !== RunStatus.RUNNING && run.status !== RunStatus.READY;
};

interface NewLessonProps {
  today: Today;
  /** Error from when the run ended. Shown if the stored run has none. */
  errorReason: string | null;
  /** Null until it is loaded. */
  status: AppStatus | null;
  onCheckStatus: () => void;
  source: RunSource;
  onSourceChange: (source: RunSource) => void;
  onStarted: (run: Run) => void;
}

/** Starts a lesson, or continues the one that stopped. */
export const NewLesson = ({
  today,
  errorReason,
  status,
  onCheckStatus,
  source,
  onSourceChange,
  onStarted,
}: NewLessonProps) => {
  const { run, lesson, date } = today;
  const isPaste = source === Source.PASTE;
  const { data: settings } = useGet<Settings>(apiPaths.settings);
  const pasted = useGet<NextPasted | null>(isPaste ? apiPaths.paste : null);
  const [pasteNew, setPasteNew] = useState(false);
  const { busy: starting, error, run: act } = useAction();
  const follow = async (id: string) => onStarted(await get<Run>(apiPaths.run(id)));
  const form = usePasteForm(follow);
  const busy = starting || form.busy;
  const start = (request: RunRequest) =>
    void act(async () => {
      const { id } = await post<RunStarted>(apiPaths.runs, request);
      await follow(id);
    });

  const stopped = isUnfinished(run) ? run : null;
  const waiting = pasteNew ? null : pasted.data;
  const usesForm = isPaste && !waiting;
  const canStart = !busy && !pasted.isFirstLoad && canMake(status, source);
  const needsSetup = status !== null && !canMake(status, source);
  const level = settings?.level ?? null;

  const choice = (
    <>
      <SourceSelect source={source} disabled={busy} onSourceChange={onSourceChange} />
      {level && source !== Source.TADOKU && (
        <p className={styles.meta}>
          Level: {level} · <Link to={AppRoute.SETTINGS}>change in Settings</Link>
        </p>
      )}
      <div className={styles.actions}>
        <Button
          variant={stopped ? 'secondary' : 'primary'}
          busy={busy}
          disabled={!canStart || (usesForm && !form.canSubmit)}
          onClick={() => {
            if (usesForm) form.makeLesson();
            else start(stopped || lesson || isPaste ? { new_run: true, source } : { source });
          }}
        >
          {isPaste ? pasteLabel(waiting) : makeLabel(stopped !== null, lesson !== null)}
        </Button>
        {!stopped && lesson && <Link to={AppRoute.TODAY}>Back to today&apos;s lesson</Link>}
      </div>
      {starting && <p role="status">Starting...</p>}
      <ErrorText error={error} />
    </>
  );

  let preview: ReactNode = null;
  if (isPaste) {
    preview = (
      <>
        {pasted.error && <LoadState error={pasted.error} onRetry={pasted.reload} />}
        {waiting ? (
          <WaitingText text={waiting} onPasteNew={() => setPasteNew(true)} />
        ) : (
          !pasted.isFirstLoad && (
            <Card>
              <PasteForm form={form} submitDisabled={!canStart}>
                {pasted.data && (
                  <Button variant="link" onClick={() => setPasteNew(false)}>
                    Cancel
                  </Button>
                )}
              </PasteForm>
            </Card>
          )
        )}
      </>
    );
  } else if (!stopped) {
    preview = <WhatNext source={source} level={level} />;
  }

  if (stopped) {
    return (
      <div className={styles.stopped}>
        <RunNotice
          run={stopped}
          errorReason={errorReason}
          disabled={busy || !canMake(status, stopped.source)}
          onStart={start}
        />
        <div className={styles.side}>
          <Card>
            <h2>Or make a different one</h2>
            {choice}
            <p className={styles.hint}>{keptNote(stopped)}</p>
          </Card>
          {status && (needsSetup || !canMake(status, stopped.source)) && (
            <SetupList status={status} onCheck={onCheckStatus} />
          )}
          {!needsSetup && preview}
        </div>
      </div>
    );
  }
  return (
    <div className={styles.start}>
      <div>
        <StartIntro
          date={date}
          hasLesson={lesson !== null}
          missingFrom={needsSetup ? status : null}
        />
        {choice}
      </div>
      <div className={styles.side}>
        {needsSetup ? <SetupList status={status} onCheck={onCheckStatus} /> : preview}
      </div>
    </div>
  );
};

const makeLabel = (stopped: boolean, hasLesson: boolean): string => {
  if (stopped) return 'Make a new lesson';
  return hasLesson ? 'Make another lesson' : "Make today's lesson";
};

const pasteLabel = (waiting: NextPasted | null): string => {
  const isLater = waiting !== null && waiting.part > 1;
  return `Make a lesson from ${isLater ? `part ${waiting.part}` : 'this text'}`;
};

/** What happens to the stopped lesson if a new one is made. */
const keptNote = ({ status, resumable }: UnfinishedRun): string => {
  const section = 'in the Library under Stopped while being made';
  if (status === RunStatus.FAILED) {
    return `The drafts of this lesson stay ${section} for two days.`;
  }
  return `This lesson stays ${section}.${resumable ? ' You can resume it there later.' : ''}`;
};
