import { useEffect, useEffectEvent } from 'react';
import { apiPaths } from '../../api/paths';
import type { Making, Run } from '../../api/types';
import { Disclosure } from '../../components/Disclosure';
import { Notice } from '../../components/Notice';
import { StepIcon } from '../../components/StepIcon';
import { useGet } from '../../hooks/useGet';
import { classNames } from '../../utils/classNames';
import { DraftChecks } from './DraftChecks';
import { describeStep } from './runPosition';
import styles from './RunProgress.module.css';
import { runSteps, type StepState } from './runSteps';
import { RunTitle } from './RunTitle';
import { useRunEvents, type OnRunEnd } from './useRunEvents';

const STATES: Record<StepState, string> = {
  done: 'Done',
  active: 'Working...',
  pending: 'Waiting',
  skipped: 'Skipped in a remake',
};

const NOTE = 'This takes a few minutes. You can leave this page; the lesson keeps going.';
const REMAKE_NOTE =
  'When the remake is done, the old lesson moves to Outdated lessons in the Library. If it fails, the old lesson stays as it is. You can leave this page; the remake keeps going.';

interface RunProgressProps {
  run: Pick<
    Run,
    'id' | 'source' | 'target_level' | 'lesson_date' | 'is_remake' | 'remade_from_date'
  >;
  onEnd: OnRunEnd;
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
  const active = steps.find((step) => step.state === 'active')?.node;
  const drafts = making?.drafts ?? [];
  return (
    <section aria-label="Progress" className={styles.screen}>
      <RunTitle
        run={run}
        title={run.is_remake ? 'Remaking the lesson' : 'Making the lesson'}
        article={making?.article ?? null}
      />
      <Notice tone="accent">
        <p role="status" className={styles.now}>
          {events.length > 0 && active ? describeStep(active, drafts) : 'Starting...'}
        </p>
        <p>{run.is_remake ? REMAKE_NOTE : NOTE}</p>
      </Notice>
      <div className={styles.scroll}>
        <ol aria-label="Steps" className={styles.steps}>
          {steps.map((step) => (
            <li
              key={step.node}
              className={classNames(styles.step, styles[step.state])}
              aria-current={step.state === 'active' ? 'step' : undefined}
            >
              <StepIcon state={step.state} />
              <span className={styles.name}>{step.name}</span>
              <span className={styles.state}>{STATES[step.state]}</span>
              {step.node === 'simplifier' && drafts.length > 0 && (
                <div className={styles.drafts}>
                  <DraftChecks drafts={drafts} currentNode={active} />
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
