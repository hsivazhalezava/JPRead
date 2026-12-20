import { RunStatus, type LLMCall, type Making } from '../../api/types';
import { StepIcon } from '../../components/StepIcon';
import { classNames } from '../../utils/classNames';
import { count, seconds } from '../../utils/format';
import type { PipelineNode } from '../../utils/pipeline';
import { ArticleInfo } from './ArticleInfo';
import { checkReport, failedCalls, madeSteps, modelsOf, total, type MadeStep } from './making';
import styles from './Pipeline.module.css';

/** What a step uses besides, or instead of, a model. */
const USES: Partial<Record<PipelineNode, string>> = {
  split: 'code',
  guardrail: 'code',
  grader: 'code and word list',
  annotate: 'code',
  speech: 'VOICEVOX',
  finalize: 'code',
  pick_book: 'code',
  package: 'tadoku.org',
};

const STATE_NAMES = {
  done: null, // the sign says it
  active: 'Working...',
  stopped: 'Stopped here',
  pending: 'Not reached',
};

interface PipelineProps {
  making: Making;
}

/** Every step with its result and requests, as far as they are stored. */
export const Pipeline = ({ making }: PipelineProps) => {
  return (
    <>
      <ol aria-label="Steps" className={styles.steps}>
        {madeSteps(making).map((step) => (
          <li key={step.node} className={styles.step}>
            <StepIcon state={step.state} />
            <div>
              <div className={styles.title}>
                <strong>{step.name}</strong>
                <span className={styles.muted}>{usesOf(step)}</span>
                {STATE_NAMES[step.state] && (
                  <span className={classNames(step.state === 'stopped' && styles.stopped)}>
                    {STATE_NAMES[step.state]}
                  </span>
                )}
              </div>
              <StepResult step={step} making={making} />
            </div>
            <StepRequests calls={step.calls} />
          </li>
        ))}
      </ol>
      <Totals calls={making.llm_calls} />
    </>
  );
};

const usesOf = ({ node, state, calls }: MadeStep): string => {
  if (state === 'pending') return '';
  const uses = [USES[node], ...modelsOf(calls)].filter(Boolean).join(', ');
  if (uses) return uses;
  return state === 'done' ? 'no request needed' : '';
};

interface StepResultProps extends PipelineProps {
  step: MadeStep;
}

const StepResult = ({ step, making }: StepResultProps) => {
  const { drafts, article, part, parts_total: partsTotal, run } = making;
  switch (step.node) {
    case 'curator':
    case 'pick_book':
      return article && <ArticleInfo article={article} reason={making.curator_reason} />;
    case 'split':
      if (partsTotal === null) return null;
      return <p>{partsTotal === 1 ? 'One part' : `Part ${part} of ${partsTotal}`}</p>;
    case 'simplifier':
      return <DraftVerdicts making={making} />;
    case 'guardrail':
    case 'grader':
    case 'fidelity': {
      const reports = drafts.map((d) => checkReport(step.node, d)).filter((r) => r !== null);
      if (reports.length === 0) return step.state === 'done' ? <p>No result is stored</p> : null;
      const passed = reports.filter((r) => r.passed).length;
      return (
        <p>
          {passed} of {count(reports.length, 'draft')} passed
        </p>
      );
    }
    case 'finalize':
      return run.status === RunStatus.READY ? <p>Lesson saved</p> : null;
    default:
      return null;
  }
};

const DraftVerdicts = ({ making }: PipelineProps) => {
  if (making.drafts.length === 0) return null;
  return (
    <ul aria-label="Drafts" className={styles.drafts}>
      {making.drafts.map((draft) => (
        <li key={draft.index}>
          <span>
            Draft {draft.index}
            {draft.chosen && ', used'}
          </span>
          <CheckSign name="Facts" report={draft.facts} />
          <CheckSign name="Level" report={draft.grade} />
          <CheckSign name="Fidelity" report={draft.fidelity} />
        </li>
      ))}
    </ul>
  );
};

interface CheckSignProps {
  name: string;
  report: { passed: boolean } | null;
}

/** Only a sign, so that a draft fits on one line. Its tab has the details. */
const CheckSign = ({ name, report }: CheckSignProps) => {
  if (!report) {
    return (
      <span role="img" aria-label={`${name}: not checked`} className={styles.muted}>
        {name} -
      </span>
    );
  }
  const { passed } = report;
  return (
    <span
      role="img"
      aria-label={`${name}: ${passed ? 'passed' : 'failed'}`}
      className={passed ? styles.passed : styles.failed}
    >
      {name} {passed ? '✓' : '✗'}
    </span>
  );
};

interface CallsProps {
  calls: LLMCall[];
}

/** Empty for a step that made none. */
const StepRequests = ({ calls }: CallsProps) => {
  const failed = failedCalls(calls);
  return (
    <div className={styles.requests}>
      {calls.length > 0 && (
        <>
          <div>{count(calls.length, 'request')}</div>
          {failed > 0 && <div>{failed} failed</div>}
          <div>{seconds(total(calls, 'duration_ms'))}</div>
        </>
      )}
    </div>
  );
};

const Totals = ({ calls }: CallsProps) => {
  if (calls.length === 0) return null;
  const perModel = modelsOf(calls).map((model) => {
    return `${calls.filter((call) => call.model === model).length} to ${model}`;
  });
  const failed = failedCalls(calls);
  return (
    <p className={styles.totals}>
      Requests: {perModel.join(', ')}
      {failed > 0 && ` (${failed} failed)`}. Time in requests:{' '}
      {seconds(total(calls, 'duration_ms'))}. Tokens: {total(calls, 'input_tokens')} in,{' '}
      {total(calls, 'output_tokens')} out.
    </p>
  );
};
