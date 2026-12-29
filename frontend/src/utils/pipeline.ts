import { Source, type Draft, type Making, type Run } from '../api/types';

/** The graph's nodes that are shown as steps. */
export type PipelineNode =
  | 'curator'
  | 'content_check'
  | 'split'
  | 'simplifier'
  | 'guardrail'
  | 'grader'
  | 'fidelity'
  | 'translator'
  | 'annotate'
  | 'speech'
  | 'finalize'
  | 'pick_book'
  | 'package';

export interface PipelineStep {
  node: PipelineNode;
  name: string;
}

/** The graph's nodes in order (backend/digest/graph/build.py). */
const PIPELINE: PipelineStep[] = [
  { node: 'curator', name: 'Pick article' },
  { node: 'content_check', name: 'Topic check' },
  { node: 'split', name: 'Split' },
  { node: 'simplifier', name: 'Simplify' },
  { node: 'guardrail', name: 'Fact check' },
  { node: 'grader', name: 'Level check' },
  { node: 'fidelity', name: 'Fidelity check' },
  { node: 'translator', name: 'Translate' },
  { node: 'annotate', name: 'Furigana' },
  { node: 'speech', name: 'Audio' },
  { node: 'finalize', name: 'Save' },
];
/** A Tadoku book only has to be downloaded. */
const BOOK_PIPELINE: PipelineStep[] = [
  { node: 'pick_book', name: 'Pick book' },
  { node: 'package', name: 'Download' },
];
/** Skipped at N1, which keeps the original text. */
export const ADAPTATION: PipelineNode[] = ['simplifier', 'guardrail', 'grader', 'fidelity'];

/** Skipped in a remake, because its text is chosen already. */
const CHOOSING: PipelineNode[] = ['curator', 'content_check', 'split'];

/** Steps that the configuration and llm_calls name differently from the graph. */
const MODEL_STEPS: Partial<Record<PipelineNode, string>> = {
  grader: 'grammar_check',
  fidelity: 'fidelity_check',
};

/** The name of a step where models and requests are stored by step. */
export const modelStepOf = (node: PipelineNode): string => MODEL_STEPS[node] ?? node;

export type RunKind = Pick<Run, 'source' | 'target_level' | 'is_remake'>;

/** The steps a run goes through. The only place with their names. */
export const pipelineOf = ({
  source,
  target_level,
}: Pick<RunKind, 'source' | 'target_level'>): PipelineStep[] => {
  if (source === Source.TADOKU) return BOOK_PIPELINE;
  if (target_level === 'N1') return PIPELINE.filter((s) => !ADAPTATION.includes(s.node));
  return PIPELINE;
};

export const isSkipped = (node: PipelineNode, run: Pick<RunKind, 'is_remake'>): boolean => {
  return run.is_remake && CHOOSING.includes(node);
};

/** The step an unfinished run is at, or stopped at. */
export const currentNode = ({ run, next_node, drafts }: Making): PipelineNode | undefined => {
  const steps = pipelineOf(run);
  if (next_node && next_node !== 'reject') return steps.find((s) => s.node === next_node)?.node;
  if (drafts.length === 0) {
    return steps.find((s) => !isSkipped(s.node, run))?.node; // it stopped before anything was stored
  }
  // The graph ends without a lesson if no draft is left that could be used.
  return drafts.some((draft) => draft.fidelity) ? 'fidelity' : 'guardrail';
};

/** Whether the draft goes on to the fidelity check. If no draft does, the last check is of the
 *  easiest one, which the server picks. */
export const isReadyForFidelity = ({ facts, grade, fidelity }: Draft): boolean => {
  return facts?.passed === true && grade?.passed === true && fidelity === null;
};

/** Number of the draft that a step works on. Null if it is not about one, or not known. */
export const draftAt = (node: PipelineNode, drafts: Draft[]): number | null => {
  const last = drafts.at(-1);
  switch (node) {
    case 'simplifier':
      return drafts.length + 1; // stored once it is written
    case 'guardrail':
    case 'grader':
      return last?.index ?? null;
    case 'fidelity':
      return last && isReadyForFidelity(last) ? last.index : null;
    default:
      return null;
  }
};

/** Where a run stopped, such as "draft 2, level check". */
export const describeStop = (making: Making): string | null => {
  const node = currentNode(making);
  const step = pipelineOf(making.run).find((s) => s.node === node);
  if (!step) return null;
  const draft = draftAt(step.node, making.drafts);
  if (step.node === 'simplifier') return `draft ${draft}`; // it was being written
  return draft ? `draft ${draft}, ${step.name.toLowerCase()}` : `the step "${step.name}"`;
};
