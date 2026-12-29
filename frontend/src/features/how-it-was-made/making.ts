import {
  RunStatus,
  type Draft,
  type GradeReport,
  type LLMCall,
  type Making,
} from '../../api/types';
import { count, percent } from '../../utils/format';
import {
  ADAPTATION,
  currentNode,
  draftAt,
  isSkipped,
  modelStepOf,
  pipelineOf,
  type PipelineNode,
  type PipelineStep,
} from '../../utils/pipeline';

const OK = 'ok'; // outcome in llm_calls

/** After the drafts. */
const LAST_NODES: readonly PipelineNode[] = ['translator', 'annotate', 'speech', 'finalize'];

export type StepState = 'done' | 'passed' | 'failed' | 'active' | 'stopped' | 'pending' | 'skipped';

export interface MadeStep extends PipelineStep {
  id: string;
  state: StepState;
  /** Number of the draft it worked on. Null for a step of the whole run. */
  draft: number | null;
  calls: LLMCall[];
}

export interface DraftRow {
  number: number;
  /** Null while it is being written. */
  draft: Draft | null;
  steps: MadeStep[];
}

export interface MadeSteps {
  before: MadeStep[];
  rows: DraftRow[];
  after: MadeStep[];
}

/** The report of a draft from the step with this node. Null also for steps that check nothing. */
const checkReport = (node: PipelineNode, draft: Draft): { passed: boolean } | null => {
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

const callsOf = (node: PipelineNode, calls: LLMCall[]): LLMCall[] => {
  return calls.filter((call) => call.node === modelStepOf(node));
};

/** Every step of the run. The steps of the drafts are there once for each draft. */
export const madeSteps = (making: Making): MadeSteps => {
  const { run, drafts, llm_calls: calls } = making;
  const steps = pipelineOf(run);
  const current = run.status === RunStatus.READY ? undefined : currentNode(making);
  const position = current ? steps.findIndex((step) => step.node === current) : steps.length;
  const here: StepState = run.status === RunStatus.RUNNING ? 'active' : 'stopped';

  const wholeRun = steps.flatMap((step, i): MadeStep[] => {
    if (ADAPTATION.includes(step.node)) return [];
    const state = (): StepState => {
      if (isSkipped(step.node, run)) return 'skipped';
      if (i === position) return here;
      return i < position ? 'done' : 'pending';
    };
    return [
      { ...step, id: step.node, state: state(), draft: null, calls: callsOf(step.node, calls) },
    ];
  });

  const currentDraft = current ? draftAt(current, drafts) : null;
  const draftState = (node: PipelineNode, number: number, draft: Draft | null): StepState => {
    const report = draft && checkReport(node, draft);
    if (report) return report.passed ? 'passed' : 'failed';
    if (node === current && number === currentDraft) return here;
    return node === 'simplifier' ? 'done' : 'pending';
  };
  const row = (number: number, draft: Draft | null): DraftRow => ({
    number,
    draft,
    steps: steps
      .filter((step) => ADAPTATION.includes(step.node))
      .map((step) => ({
        ...step,
        id: `${step.node}-${number}`,
        state: draftState(step.node, number, draft),
        draft: number,
        calls: callsOf(step.node, calls).filter((call) => call.draft === number),
      })),
  });
  const rows = drafts.map((draft) => row(draft.index, draft));
  if (current === 'simplifier') rows.push(row(drafts.length + 1, null));

  return {
    before: wholeRun.filter((step) => !LAST_NODES.includes(step.node)),
    rows,
    after: wholeRun.filter((step) => LAST_NODES.includes(step.node)),
  };
};

export const allSteps = ({ before, rows, after }: MadeSteps): MadeStep[] => {
  return [...before, ...rows.flatMap((row) => row.steps), ...after];
};

/** The step to show first: where the run is or stopped, or else what sent a draft back. */
export const firstToShow = (made: MadeSteps): MadeStep | undefined => {
  const steps = allSteps(made);
  return (
    steps.find(({ state }) => state === 'active' || state === 'stopped') ??
    steps.find(({ state }) => state === 'failed') ??
    steps.find(({ state }) => state !== 'skipped')
  );
};

/** Whether requests of this step were made for drafts, but it is not known for which. */
export const hasUnmatchedCalls = ({ node, draft }: MadeStep, calls: LLMCall[]): boolean => {
  return draft !== null && callsOf(node, calls).some((call) => call.draft === null);
};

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

/** Empty for a skipped step, and for one whose model is not known, because it made no request. */
export const usesOf = ({ node, state, calls }: MadeStep): string => {
  if (state === 'skipped') return '';
  return [USES[node], ...modelsOf(calls)].filter(Boolean).join(', ');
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

export const totalTokens = (calls: LLMCall[]): number => {
  return total(calls, 'input_tokens') + total(calls, 'output_tokens');
};

export const modelsOf = (calls: LLMCall[]): string[] => {
  return [...new Set(calls.map((call) => call.model))];
};

/** Names of the steps that made these requests. */
export const stepNamesOf = ({ run }: Making, calls: LLMCall[]): string[] => {
  return pipelineOf(run)
    .filter((step) => callsOf(step.node, calls).length > 0)
    .map((step) => step.name);
};

export const levelSummary = (grade: GradeReport, level: string): string => {
  const about = grade.estimated_level ? `About ${grade.estimated_level}. ` : '';
  return `${about}${percent(grade.coverage)} of the words with a JLPT level are at ${level} or below.`;
};

const backWith = ({ grade }: Draft, failed: MadeStep[]): string => {
  const patterns = grade?.offending_grammar.length ?? 0;
  const onlyLevel = failed.every((step) => step.node === 'grader');
  return onlyLevel && patterns > 0 ? count(patterns, 'grammar problem') : 'the problems found';
};

export interface SentBack {
  /** The last check that failed before the next draft was written. */
  node: PipelineNode;
  text: string;
}

/** Why a draft was followed by another one. Null if no failed check is stored. */
export const sentBack = ({ draft, steps }: DraftRow): SentBack | null => {
  if (!draft) return null;
  const failed = steps.filter((step) => step.state === 'failed');
  // After the last draft, a draft that failed these can still get its fidelity checked.
  const early = failed.filter((step) => step.node !== 'fidelity');
  const reasons = early.length > 0 ? early : failed;
  const last = reasons.at(-1);
  if (!last) return null;
  const names = reasons.map((step, i) => (i === 0 ? step.name : step.name.toLowerCase()));
  return {
    node: last.node,
    text: `${names.join(' and ')} failed: back to Simplify with ${backWith(draft, reasons)}`,
  };
};
