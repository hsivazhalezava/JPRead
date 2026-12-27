import type { Draft, Making } from '../../api/types';
import { currentNode, pipelineOf, type PipelineNode } from '../../utils/pipeline';

const DOING: Record<PipelineNode, string> = {
  curator: 'picking an article',
  content_check: 'checking the topic',
  split: 'splitting the text',
  simplifier: 'simplifying',
  guardrail: 'checking the facts',
  grader: 'checking the level',
  fidelity: 'checking the fidelity to the original',
  translator: 'translating',
  annotate: 'adding furigana and the glossary',
  speech: 'making the audio',
  finalize: 'saving the lesson',
  pick_book: 'picking a book',
  package: 'downloading the book',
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

/** What a step is doing now, such as "Draft 2: checking the level". */
export const describeStep = (node: PipelineNode, drafts: Draft[]): string => {
  const draft = draftAt(node, drafts);
  const doing = DOING[node];
  return draft ? `Draft ${draft}: ${doing}` : doing.charAt(0).toUpperCase() + doing.slice(1);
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
