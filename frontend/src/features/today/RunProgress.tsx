import type { Run } from '../../api/types';
import { Disclosure } from '../../components/Disclosure';
import { runSteps, type StepState } from './runSteps';
import { useRunEvents } from './useRunEvents';

const STATE_NAMES: Record<StepState, string> = {
  done: 'done',
  active: 'in progress',
  pending: 'not started',
};

interface RunProgressProps {
  run: Pick<Run, 'id' | 'source' | 'target_level'>;
  onEnd: (error: string | null) => void;
}

export const RunProgress = ({ run, onEnd }: RunProgressProps) => {
  const events = useRunEvents(run.id, onEnd);
  const messages = events.filter((event) => event.type === 'progress');
  return (
    <section aria-label="Progress">
      <h2>Making the lesson</h2>
      <p>This takes a few minutes. You can leave this page; the lesson keeps going.</p>
      <p role="status">{messages.at(-1)?.message ?? 'Starting...'}</p>
      <ol>
        {runSteps(events, run).map((step) => (
          <li key={step.node} aria-current={step.state === 'active' ? 'step' : undefined}>
            {step.name}: {STATE_NAMES[step.state]}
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
    </section>
  );
};
