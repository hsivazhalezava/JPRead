import { Source, type Making, type Run } from '../api/types';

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
const ADAPTATION: PipelineNode[] = ['simplifier', 'guardrail', 'grader', 'fidelity'];

export type RunKind = Pick<Run, 'source' | 'target_level'>;

/** The steps a run goes through. The only place with their names. */
export const pipelineOf = ({ source, target_level }: RunKind): PipelineStep[] => {
  if (source === Source.TADOKU) return BOOK_PIPELINE;
  if (target_level === 'N1') return PIPELINE.filter((s) => !ADAPTATION.includes(s.node));
  return PIPELINE;
};

/** The step an unfinished run is at, or stopped at. */
export const currentNode = ({ run, next_node, drafts }: Making): PipelineNode | undefined => {
  const steps = pipelineOf(run);
  if (next_node && next_node !== 'reject') return steps.find((s) => s.node === next_node)?.node;
  if (drafts.length === 0) return steps[0]?.node; // it stopped before anything was stored
  // The graph ends without a lesson if no draft is left that could be used.
  return drafts.some((draft) => draft.fidelity) ? 'fidelity' : 'guardrail';
};
