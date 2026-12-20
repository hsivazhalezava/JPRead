import { Link } from 'react-router';
import { get, post } from '../../api/client';
import { apiPaths } from '../../api/paths';
import {
  RunStatus,
  Source,
  type AppStatus,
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
import { useAction } from '../../hooks/useAction';
import { useGet } from '../../hooks/useGet';
import { formatDay } from '../../utils/format';
import { AppRoute } from '../../utils/routes';
import { PasteSource } from '../paste/PasteSource';
import { RunNotice } from './RunNotice';
import { canMake } from './setup';
import { SetupNotice } from './SetupNotice';
import { SourceSelect } from './SourceSelect';
import styles from './Today.module.css';
import { WhatNext } from './WhatNext';

const isUnfinished = (run: Run | null): run is UnfinishedRun => {
  return run !== null && run.status !== RunStatus.RUNNING && run.status !== RunStatus.READY;
};

interface NewLessonProps {
  today: Today;
  /** Why the last run stopped, if the stored run does not say. */
  reason: string | null;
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
  reason,
  status,
  onCheckStatus,
  source,
  onSourceChange,
  onStarted,
}: NewLessonProps) => {
  const { run, lesson } = today;
  const { data: settings } = useGet<Settings>(apiPaths.settings);
  const { busy, error, run: act } = useAction();
  const canStart = (from: string) => !busy && canMake(status, from);
  const follow = async (id: string) => onStarted(await get<Run>(apiPaths.run(id)));
  const start = (request: RunRequest) =>
    void act(async () => {
      const { id } = await post<RunStarted>(apiPaths.runs, request);
      await follow(id);
    });

  const stopped = isUnfinished(run) ? run : null;
  const isPaste = source === Source.PASTE; // needs a text first, so it has its own buttons
  const level = settings?.level ?? null;
  const choice = (
    <>
      <SourceSelect source={source} disabled={busy} onSourceChange={onSourceChange} />
      {level && source !== Source.TADOKU && (
        <p className={styles.meta}>
          Level: {level} · <Link to={AppRoute.SETTINGS}>change in Settings</Link>
        </p>
      )}
      {!isPaste && (
        <Button
          variant={stopped ? 'secondary' : 'primary'}
          busy={busy}
          disabled={!canStart(source)}
          onClick={() => start(stopped || lesson ? { new_run: true, source } : { source })}
        >
          {makeLabel(stopped !== null, lesson !== null)}
        </Button>
      )}
      {busy && <p role="status">Starting...</p>}
      <ErrorText error={error} />
    </>
  );
  return (
    <div className={stopped ? styles.stopped : styles.start}>
      {stopped ? (
        <RunNotice
          run={stopped}
          reason={reason}
          disabled={!canStart(stopped.source)}
          onStart={start}
        />
      ) : (
        <div>
          <Intro date={today.date} hasLesson={lesson !== null} />
          {choice}
        </div>
      )}
      <div className={styles.side}>
        {stopped && (
          <Card>
            <h2>Or make a different one</h2>
            {choice}
          </Card>
        )}
        {status && (
          <SetupNotice
            status={status}
            sources={stopped ? [stopped.source, source] : [source]}
            onCheck={onCheckStatus}
          />
        )}
        {isPaste && canMake(status, source) && (
          <PasteSource
            disabled={!canStart(source)}
            onContinue={() => start({ new_run: true, source })}
            onStarted={follow}
          />
        )}
        {!stopped && !isPaste && canMake(status, source) && (
          <WhatNext source={source} level={level} />
        )}
      </div>
    </div>
  );
};

const makeLabel = (stopped: boolean, hasLesson: boolean): string => {
  if (stopped) return 'Make a new lesson';
  return hasLesson ? 'Make another lesson' : "Make today's lesson";
};

interface IntroProps {
  date: string;
  hasLesson: boolean;
}

const Intro = ({ date, hasLesson }: IntroProps) => {
  return (
    <>
      <p className={styles.meta}>Today · {formatDay(date)}</p>
      <h1 className={styles.heading}>
        {hasLesson ? 'Make another lesson' : 'No lesson for today yet'}
      </h1>
      <p>
        {hasLesson ? (
          <>
            Today&apos;s lesson stays in the Library. Pick a source for one more.{' '}
            <Link to={AppRoute.TODAY}>Back to today&apos;s lesson</Link>
          </>
        ) : (
          "Pick a source and make today's lesson. It takes a few minutes."
        )}
      </p>
    </>
  );
};
