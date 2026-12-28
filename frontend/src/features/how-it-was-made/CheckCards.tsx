import type { ReactNode } from 'react';
import type { FactReport, FidelityIssue, FidelityReport, GradeReport } from '../../api/types';
import { Card } from '../../components/Card';
import { LevelProblems } from '../../components/LevelProblems';
import { reportVerdict, VerdictChip } from '../../components/VerdictChip';
import styles from './CheckCards.module.css';
import { longSentence } from './draftMarks';
import { levelSummary } from './making';

interface CheckCardProps {
  name: string;
  /** What did the check. */
  uses: string;
  report: { passed: boolean };
  children: ReactNode;
}

const CheckCard = ({ name, uses, report, children }: CheckCardProps) => {
  return (
    <Card aria-label={name} padding="small" className={styles.card}>
      <header>
        <div>
          <h3>{name}</h3>
          <div className={styles.muted}>{uses}</div>
        </div>
        <VerdictChip verdict={reportVerdict(report)} />
      </header>
      {children}
    </Card>
  );
};

interface FactsCardProps {
  facts: FactReport;
  uses: string;
}

export const FactsCard = ({ facts, uses }: FactsCardProps) => {
  return (
    <CheckCard name="Facts" uses={uses} report={facts}>
      <ul className={styles.issues}>
        {facts.problems.map((problem) => (
          <li key={problem}>{problem}</li>
        ))}
      </ul>
    </CheckCard>
  );
};

interface FidelityCardProps {
  fidelity: FidelityReport;
  uses: string;
}

export const FidelityCard = ({ fidelity, uses }: FidelityCardProps) => {
  return (
    <CheckCard name="Fidelity" uses={uses} report={fidelity}>
      <ul className={styles.issues}>
        {fidelity.issues.map((issue) => (
          <li key={issue.kind + issue.draft_quote + issue.source_quote}>
            <Issue issue={issue} />
          </li>
        ))}
      </ul>
    </CheckCard>
  );
};

interface IssueProps {
  issue: FidelityIssue;
}

const Issue = ({ issue }: IssueProps) => {
  const { severity, kind, draft_quote: draft, source_quote: source, explanation } = issue;
  const about =
    severity === 'major' ? 'Not faithful to the source' : 'Minor difference from the source';
  return (
    <>
      <strong>
        {about}, {kind}:
      </strong>{' '}
      {draft ? <q lang="ja">{draft}</q> : 'Missing from the text'}
      {source && (
        <>
          {' '}
          (source: <q lang="ja">{source}</q>)
        </>
      )}
      . {explanation}
    </>
  );
};

interface LevelCardProps {
  grade: GradeReport;
  level: string;
  /** Of the draft. */
  text: string;
  uses: string;
}

export const LevelCard = ({ grade, level, text, uses }: LevelCardProps) => {
  const groups: Group[] = [
    {
      label: `Words above ${level}`,
      items: grade.words_above.map((word) => ({ text: word.word, level: word.level })),
    },
    {
      label: 'Words without a JLPT level',
      items: grade.unlisted_words.map((word) => ({ text: word, level: null })),
    },
    {
      label: 'Grammar one level above, within the limit',
      items: grade.next_level_grammar.map((issue) => ({ text: issue.pattern, level: issue.level })),
    },
    {
      label: 'Words you know, not counted',
      items: grade.known_words.map((word) => ({ text: word.word, level: word.level })),
    },
    {
      label: 'Grammar you know, not counted',
      items: grade.known_grammar.map((issue) => ({ text: issue.pattern, level: issue.level })),
    },
  ];
  return (
    <CheckCard name="Level" uses={uses} report={grade}>
      <p>{levelSummary(grade, level)}</p>
      {grade.stage === 'code' && <p>Grammar was not checked.</p>}
      {grade.length_note && <p>{grade.length_note}</p>}
      <LevelProblems grade={grade} />
      {groups.map((group) => (
        <Items key={group.label} {...group} />
      ))}
      {grade.warnings.length > 0 && (
        <>
          <h4>Warnings</h4>
          {grade.warnings.map((warning) => {
            const long = longSentence(warning, text);
            return <p key={warning}>{long ? `${long.label}. Marked in the text.` : warning}</p>;
          })}
        </>
      )}
    </CheckCard>
  );
};

interface Group {
  label: string;
  items: { text: string; level: string | null }[];
}

const Items = ({ label, items }: Group) => {
  if (items.length === 0) return null;
  return (
    <>
      <h4>
        {label}: {items.length}
      </h4>
      <ul aria-label={label} className={styles.items}>
        {items.map((item, i) => (
          <li key={i}>
            <span lang="ja">{item.text}</span>
            {item.level && <span className={styles.muted}> {item.level}</span>}
          </li>
        ))}
      </ul>
    </>
  );
};
