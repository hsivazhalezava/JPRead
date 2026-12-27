import type { Draft } from '../../api/types';
import { draftAt, type PipelineNode } from '../../utils/pipeline';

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

/** What a step is doing now, such as "Draft 2: checking the level". */
export const describeStep = (node: PipelineNode, drafts: Draft[]): string => {
  const draft = draftAt(node, drafts);
  const doing = DOING[node];
  return draft ? `Draft ${draft}: ${doing}` : doing.charAt(0).toUpperCase() + doing.slice(1);
};
