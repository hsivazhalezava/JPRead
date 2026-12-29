import type { ReactNode } from 'react';
import { Source, type Draft, type Making } from '../../api/types';
import { Button } from '../../components/Button';
import { classNames } from '../../utils/classNames';
import {
  formatDate,
  formatNumber,
  joinWords,
  originalLabel,
  percent,
  seconds,
} from '../../utils/format';
import {
  failedCalls,
  hasUnmatchedCalls,
  levelSummary,
  total,
  totalTokens,
  usesOf,
  type MadeStep,
  type StepState,
} from './making';
import styles from './StepDetails.module.css';
import { STEP_STATES } from './stepStates';
import { ViewHeader, type ViewState } from './ViewHeader';

const TONES: Record<StepState, ViewState['tone']> = {
  done: 'ok',
  passed: 'ok',
  failed: 'bad',
  active: 'accent',
  stopped: 'bad',
  pending: 'neutral',
  skipped: 'neutral',
};

interface StepDetailsProps {
  step: MadeStep;
  making: Making;
  onOpenDraft: (number: number) => void;
}

/** What is stored about the step that is selected in the graph. */
export const StepDetails = ({ step, making, onOpenDraft }: StepDetailsProps) => {
  const { sign, word } = STEP_STATES[step.state];
  const draft = making.drafts.find(({ index }) => index === step.draft);
  const title = step.draft === null ? step.name : `${step.name}, draft ${step.draft}`;
  const facts = [...resultFacts(step, making, draft), ...requestFacts(step, making)];
  const isPick = step.node === 'curator' || step.node === 'pick_book';
  return (
    <section aria-label="Selected step">
      <ViewHeader
        title={title}
        state={{ sign, text: word, tone: TONES[step.state] }}
        action={
          draft ? (
            <Button variant="primary" size="small" onClick={() => onOpenDraft(draft.index)}>
              Open draft {draft.index} for all checks and its text
            </Button>
          ) : (
            isPick && <OriginalLink making={making} />
          )
        }
      />
      <dl className={styles.facts}>
        {inRows(facts).map(({ name, value, wide }) => (
          <div key={name} className={classNames(styles.fact, wide && styles.wide)}>
            <dt>{name}</dt>
            <dd>{value}</dd>
          </div>
        ))}
      </dl>
    </section>
  );
};

const OriginalLink = ({ making: { article, run } }: Pick<StepDetailsProps, 'making'>) => {
  if (!article?.url) return null;
  return <a href={article.url}>{originalLabel(run.source)}</a>;
};

interface Fact {
  name: string;
  value: ReactNode;
  /** Takes a whole row, above or below those that share one. */
  wide?: 'top' | 'bottom';
}

/** Two short facts share a row. If one is left over, it gets a row of its own. */
const inRows = (facts: Fact[]): Fact[] => {
  const short = facts.filter((fact) => !fact.wide);
  const last = short.length % 2 === 1 ? short.pop() : undefined;
  return [
    ...facts.filter((fact) => fact.wide === 'top'),
    ...short,
    ...(last ? [{ ...last, wide: 'bottom' as const }] : []),
    ...facts.filter((fact) => fact.wide === 'bottom'),
  ];
};

const ja = (text: string) => <span lang="ja">{text}</span>;

const articleFacts = ({ article, curator_reason: reason, run }: Making): Fact[] => {
  if (!article) return [];
  const { title, author, licence, published_on: published, content_tags: tags } = article;
  return [
    { name: 'Text', value: ja(title), wide: 'top' as const },
    // For a pasted text the API has only placeholders.
    ...(run.source === Source.PASTE
      ? []
      : [
          { name: 'Author', value: ja(author) },
          { name: 'Licence', value: licence },
        ]),
    ...(published ? [{ name: 'Originally published', value: formatDate(published) }] : []),
    ...(tags.length > 0 ? [{ name: 'Tags', value: tags.join(', ') }] : []),
    ...(reason ? [{ name: 'Why this one', value: reason, wide: 'bottom' as const }] : []),
  ];
};

const draftFacts = ({ length_ratio: length, topic_words: topic }: Draft): Fact[] => {
  return [
    { name: 'Length', value: `${percent(length)} of the original` },
    ...(topic.length > 0
      ? [
          {
            name: 'Topic words kept on purpose',
            value: ja(joinWords(topic)),
            wide: 'bottom' as const,
          },
        ]
      : []),
  ];
};

const levelFacts = ({ grade }: Draft, level: string): Fact[] => {
  if (!grade) return [];
  const patterns = grade.offending_grammar.length;
  const grammar = patterns > 0 ? ` Grammar above ${level}: ${patterns}.` : '';
  return [{ name: 'Result', value: levelSummary(grade, level) + grammar, wide: 'bottom' as const }];
};

/** What came out of a step, if that is stored. */
const resultFacts = ({ node }: MadeStep, making: Making, draft: Draft | undefined): Fact[] => {
  const { part, parts_total: parts, run } = making;
  switch (node) {
    case 'curator':
    case 'pick_book':
      return articleFacts(making);
    case 'split':
      if (parts === null) return [];
      return [{ name: 'Result', value: parts === 1 ? 'One part' : `Part ${part} of ${parts}` }];
    case 'simplifier':
      return draft ? draftFacts(draft) : [];
    case 'grader':
      return draft ? levelFacts(draft, run.target_level) : [];
    default:
      return [];
  }
};

const SKIPPED = 'A remade lesson starts from the same text, so this step does not run again.';

const requestFacts = (step: MadeStep, making: Making): Fact[] => {
  const { calls, state } = step;
  if (state === 'skipped') return [{ name: 'Skipped', value: SKIPPED, wide: 'bottom' }];
  const uses = usesOf(step);
  const usesFacts = uses ? [{ name: 'Uses', value: uses }] : [];
  if (hasUnmatchedCalls(step, making.llm_calls)) {
    const value = 'It is not known which ones were for this draft.';
    return [...usesFacts, { name: 'Requests', value }];
  }
  if (calls.length === 0) {
    return [...usesFacts, ...(state === 'pending' ? [] : [{ name: 'Requests', value: 'None' }])];
  }
  const failed = failedCalls(calls);
  return [
    ...usesFacts,
    { name: 'Requests', value: `${calls.length}${failed > 0 ? ` (${failed} failed)` : ''}` },
    { name: 'Time in requests', value: seconds(total(calls, 'duration_ms')) },
    { name: 'Tokens', value: formatNumber(totalTokens(calls)) },
  ];
};
