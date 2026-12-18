import { useEffect, useState } from 'react';
import { get } from '../../api/client';
import type { Run, RunEvent } from '../../api/types';

const POLL_MS = 5000;

const isRunEvent = (value: unknown): value is RunEvent => {
  if (typeof value !== 'object' || value === null || !('type' in value)) return false;
  if (value.type === 'node') return 'node' in value && 'state' in value;
  if (value.type === 'progress') return 'message' in value && typeof value.message === 'string';
  return value.type === 'status' && 'status' in value;
};

/**
 * Events of a run as they happen. Calls onEnd once, when the run has stopped.
 *
 * The final status arrives just before the server lets go of the run, so onEnd waits for the end
 * of the stream. A run started by the CLI has no stream of events: then its status is polled.
 *
 * @param runId - Give the component a key with this id, so that events do not carry over.
 * @param onEnd - Gets the reason if the run failed. Must be stable.
 */
export const useRunEvents = (runId: string, onEnd: (error: string | null) => void): RunEvent[] => {
  const [events, setEvents] = useState<RunEvent[]>([]);

  useEffect(() => {
    let ended = false;
    let final: { error: string | null } | null = null;
    let timer: number | undefined;
    const source = new EventSource(`/api/runs/${runId}/events`);

    const end = (error: string | null) => {
      if (ended) return;
      ended = true;
      source.close();
      onEnd(error);
    };
    const receive = (message: MessageEvent<string>) => {
      const event: unknown = JSON.parse(message.data);
      if (!isRunEvent(event)) return;
      setEvents((old) => [...old, event]);
      if (event.type === 'status' && event.status !== 'running') final = { error: event.error };
    };
    const poll = () => {
      get<Run>(`/runs/${runId}`).then(
        (run) => {
          if (ended) return;
          if (run.active) timer = window.setTimeout(poll, POLL_MS);
          else end(run.error);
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
      if (final) end(final.error);
      else if (source.readyState === EventSource.CLOSED && timer === undefined) poll();
      // Otherwise the browser reconnects by itself and continues after the last event.
    };
    return () => {
      ended = true;
      window.clearTimeout(timer);
      source.close();
    };
  }, [runId, onEnd]);

  return events;
};
