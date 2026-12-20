import { useEffect, useEffectEvent } from 'react';
import { apiPaths } from '../../api/paths';
import type { Making, Run } from '../../api/types';
import { Disclosure } from '../../components/Disclosure';
import { Notice } from '../../components/Notice';
import { useGet } from '../../hooks/useGet';
import { classNames } from '../../utils/classNames';
import { DraftChecks } from './DraftChecks';
import styles from './RunProgress.module.css';
import { runSteps, type StepState } from './runSteps';
import { RunTitle } from './RunTitle';
import { useRunEvents } from './useRunEvents';

const STATES: Record<StepState, { name: string; icon: string }> = {
  done: { name: 'Done', icon: '✓' },
  active: { name: 'Working…', icon: '···' },
  pending: { name: 'Waiting', icon: '' },
};

interface RunProgressProps {
  run: Pick<Run, 'id' | 'source' | 'target_level' | 'lesson_date'>;
  onEnd: (error: string | null) => void;
}

export const RunProgress = ({ run, onEnd }: RunProgressProps) => {
  const events = useRunEvents(run.id, onEnd);
  // The article and the drafts are extras, so an error here is not shown.
  const { data: making, reload } = useGet<Making>(apiPaths.making(run.id));
  const refresh = useEffectEvent(reload);
  // A step's results are stored after its "done" event, by about the time the next one starts.
  const started = events.filter((e) => e.type === 'node' && e.state === 'started').length;
  useEffect(() => {
    if (started > 0) refresh();
  }, [started]);

  const messages = events.filter((event) => event.type === 'progress');
  const steps = runSteps(events, run);
  const active = steps.find((step) => step.state === 'active')?.node ?? '';
  const drafts = making?.drafts ?? [];
  return (
    <section aria-label="Progress" className={styles.screen}>
      <RunTitle run={run} title="Making the lesson" article={making?.article ?? null} />
      <Notice>
        <p role="status">{messages.at(-1)?.message ?? 'Starting...'}</p>
        <p>This takes a few minutes. You can leave this page; the lesson keeps going.</p>
      </Notice>
      <div className={styles.scroll}>
        <ol aria-label="Steps" className={styles.steps}>
          {steps.map((step) => (
            <li
              key={step.node}
              className={classNames(styles.step, styles[step.state])}
              aria-current={step.state === 'active' ? 'step' : undefined}
            >
              <span aria-hidden="true" className={styles.icon}>
                {STATES[step.state].icon}
              </span>
              <span className={styles.name}>{step.name}</span>
              <span className={styles.state}>{STATES[step.state].name}</span>
              {step.node === 'simplifier' && drafts.length > 0 && (
                <div className={styles.drafts}>
                  <DraftChecks drafts={drafts} active={active} />
                </div>
              )}
            </li>
          ))}
        </ol>
        <Disclosure summary="All messages">
          <ul>
            {messages.map((event) => (
              <li key={event.seq}>{event.message}</li>
            ))}
          </ul>
        </Disclosure>
      </div>
    </section>
  );
};
