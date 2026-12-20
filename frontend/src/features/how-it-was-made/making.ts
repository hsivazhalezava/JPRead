import { RunStatus, type Draft, type LLMCall, type Making } from '../../api/types';
import type { StepIconState } from '../../components/StepIcon';
import { pipelineOf, type PipelineNode, type PipelineStep } from '../../utils/pipeline';

const OK = 'ok'; // outcome in llm_calls

/** Where llm_calls has another name than the graph. */
const CALL_NODES: Partial<Record<PipelineNode, string>> = {
  grader: 'grammar_check',
  fidelity: 'fidelity_check',
};

export interface MadeStep extends PipelineStep {
  state: StepIconState;
  calls: LLMCall[];
}

/** The step an unfinished run is at, or stopped at. */
const currentNode = (
  { next_node, drafts }: Making,
  steps: PipelineStep[],
): PipelineNode | undefined => {
  if (next_node && next_node !== 'reject') return steps.find((s) => s.node === next_node)?.node;
  if (drafts.length === 0) return steps[0]?.node; // it stopped before anything was stored
  // The graph ends without a lesson if no draft is left that could be used.
  return drafts.some((draft) => draft.fidelity) ? 'fidelity' : 'guardrail';
};

const hasReport = (node: PipelineNode, drafts: Draft[]): boolean => {
  return drafts.some((draft) => checkReport(node, draft) !== null);
};

/** The report of a draft from the step with this node. Null also for steps that check nothing. */
export const checkReport = (node: PipelineNode, draft: Draft): { passed: boolean } | null => {
  switch (node) {
    case 'guardrail':
      return draft.facts;
    case 'grader':
      return draft.grade;
    case 'fidelity':
      return draft.fidelity;
    default:
      return null;
  }
};

export const madeSteps = (making: Making): MadeStep[] => {
  const { run, drafts, llm_calls: calls } = making;
  const steps = pipelineOf(run);
  const current =
    run.status === RunStatus.READY
      ? steps.length
      : steps.findIndex((step) => step.node === currentNode(making, steps));

  const stateAt = (node: PipelineNode, position: number): StepIconState => {
    if (position === current) return run.status === RunStatus.RUNNING ? 'active' : 'stopped';
    // A check comes after Simplify, but has been done for the drafts before the last.
    return position < current || hasReport(node, drafts) ? 'done' : 'pending';
  };
  return steps.map((step, i) => ({
    ...step,
    state: stateAt(step.node, i),
    calls: calls.filter((call) => call.node === (CALL_NODES[step.node] ?? step.node)),
  }));
};

export const failedCalls = (calls: LLMCall[]): number => {
  return calls.filter((call) => call.outcome !== OK).length;
};

export const total = (
  calls: LLMCall[],
  field: 'input_tokens' | 'output_tokens' | 'duration_ms',
): number => {
  return calls.reduce((sum, call) => sum + (call[field] ?? 0), 0);
};

export const modelsOf = (calls: LLMCall[]): string[] => {
  return [...new Set(calls.map((call) => call.model))];
};
