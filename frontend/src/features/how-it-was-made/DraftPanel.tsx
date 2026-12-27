import type { Draft, Making } from '../../api/types';
import { reportVerdict, VerdictChip } from '../../components/VerdictChip';
import { joinWords, percent } from '../../utils/format';
import { FactsCard, FidelityCard, LevelCard } from './CheckCards';
import { markProblems } from './draftMarks';
import styles from './DraftPanel.module.css';
import { draftStatus, fixedInNext } from './drafts';
import { usesOf, type DraftRow } from './making';
import { ViewHeader } from './ViewHeader';

interface DraftPanelProps {
  row: DraftRow;
  draft: Draft;
  making: Making;
}

/** The text of a draft and what its checks found. */
export const DraftPanel = ({ row, draft, making }: DraftPanelProps) => {
  const { facts, grade, fidelity } = draft;
  const next = making.drafts.find(({ index }) => index === draft.index + 1);
  const uses = (node: string) => {
    const step = row.steps.find((s) => s.node === node);
    return step ? usesOf(step) : '';
  };
  return (
    <div className={styles.draft}>
      <ViewHeader
        title={`Draft ${draft.index}`}
        state={draftStatus(row)}
        meta={<Meta draft={draft} />}
      >
        <ul aria-label="Checks" className={styles.verdicts}>
          {[
            { name: 'Facts', report: facts },
            { name: 'Level', report: grade },
            { name: 'Fidelity', report: fidelity },
          ].map(({ name, report }) => (
            <li key={name}>
              <strong>{name}</strong> <VerdictChip verdict={reportVerdict(report)} />
            </li>
          ))}
        </ul>
      </ViewHeader>
      <div className={styles.columns}>
        {/* With tabIndex, the keyboard can scroll them. */}
        <div role="region" aria-label="Level and facts" tabIndex={0} className={styles.column}>
          {facts && facts.problems.length > 0 && (
            <FactsCard facts={facts} uses={uses('guardrail')} />
          )}
          {grade ? (
            <LevelCard
              grade={grade}
              level={making.run.target_level}
              text={draft.text}
              uses={uses('grader')}
            />
          ) : (
            <p className={styles.muted}>No level check is stored for this draft.</p>
          )}
        </div>
        <div role="region" aria-label="Text" tabIndex={0} className={styles.column}>
          {fidelity && fidelity.issues.length > 0 && (
            <FidelityCard fidelity={fidelity} uses={uses('fidelity')} />
          )}
          <DraftText draft={draft} next={next} />
        </div>
      </div>
    </div>
  );
};

interface DraftProps {
  draft: Draft;
}

const Meta = ({ draft: { length_ratio: length, topic_words: topic } }: DraftProps) => {
  return (
    <>
      {percent(length)} of the original length
      {topic.length > 0 && (
        <>
          {' · '}topic words kept on purpose: <span lang="ja">{joinWords(topic)}</span>
        </>
      )}
    </>
  );
};

interface DraftTextProps extends DraftProps {
  next: Draft | undefined;
}

const DraftText = ({ draft, next }: DraftTextProps) => {
  const { parts, missing } = markProblems(draft);
  const fixed = next ? fixedInNext(draft, next) : [];
  return (
    <section aria-label={`Text of draft ${draft.index}`}>
      <h3>Text of draft {draft.index}</h3>
      {parts.some((part) => part.marked) && (
        <p className={styles.muted}>Wavy underline: what the checks found.</p>
      )}
      {missing.length > 0 && (
        <p className={styles.muted}>
          Also found, but not in the text in these words:{' '}
          <span lang="ja">{joinWords(missing)}</span>
        </p>
      )}
      {next && fixed.length > 0 && (
        <p>
          <strong>Fixed in draft {next.index}:</strong> {fixed.join(', ')}
        </p>
      )}
      <p lang="ja" className={styles.text}>
        {parts.map((part, i) => (part.marked ? <mark key={i}>{part.text}</mark> : part.text))}
      </p>
    </section>
  );
};
