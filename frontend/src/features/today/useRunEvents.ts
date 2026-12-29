import { useEffect, useEffectEvent, useState } from 'react';
import { get } from '../../api/client';
import { API_ROOT, apiPaths } from '../../api/paths';
import { RunStatus, type Run, type RunEvent } from '../../api/types';
import { isRecord } from '../../utils/guards';

const POLL_MS = 5000;

const isRunEvent = (value: unknown): value is RunEvent => {
  if (!isRecord(value)) return false;
  switch (value.type) {
    case 'node':
      return 'node' in value && 'state' in value;
    case 'progress':
      return typeof value.message === 'string';
    case 'status':
      return 'status' in value;
    default:
      return false;
  }
};

/** Gets the reason if the run failed. */
export type OnRunEnd = (error: string | null, status: RunStatus) => void;

/**
 * Events of a run as they happen. Calls onEnd once, when the run has stopped.
 *
 * The final status arrives just before the server lets go of the run, so onEnd waits for the end
 * of the stream. A run started by the CLI has no stream of events: then its status is polled.
 *
 * @param runId - Give the component a key with this id, so that events do not carry over.
 */
export const useRunEvents = (runId: string, onEnd: OnRunEnd): RunEvent[] => {
  const [events, setEvents] = useState<RunEvent[]>([]);
  const reportEnd = useEffectEvent(onEnd);

  useEffect(() => {
    let ended = false;
    let final: Pick<Run, 'error' | 'status'> | null = null;
    let timer: number | undefined;
    const source = new EventSource(API_ROOT + apiPaths.runEvents(runId));

    const end = ({ error, status }: Pick<Run, 'error' | 'status'>) => {
      if (ended) return;
      ended = true;
      source.close();
      reportEnd(error, status);
    };
    const receive = (message: MessageEvent<string>) => {
      const event: unknown = JSON.parse(message.data);
      if (!isRunEvent(event)) return;
      setEvents((old) => [...old, event]);
      if (event.type === 'status' && event.status !== RunStatus.RUNNING) {
        final = event;
      }
    };
    const poll = () => {
      get<Run>(apiPaths.run(runId)).then(
        (run) => {
          if (ended) return;
          if (run.active) timer = window.setTimeout(poll, POLL_MS);
          else end(run);
        },
        () => {
          if (!ended) timer = window.setTimeout(poll, POLL_MS); // the server may be restarting
        },
      );
    };

    source.addEventListener('node', receive);
    source.addEventListener('progress', receive);
    source.addEventListener('status', receive);
    source.onerror = () => {
      if (final) end(final);
      else if (source.readyState === EventSource.CLOSED && timer === undefined) poll();
      // Otherwise the browser reconnects by itself and continues after the last event.
    };
    return () => {
      ended = true;
      window.clearTimeout(timer);
      source.close();
    };
  }, [runId]);

  return events;
};
