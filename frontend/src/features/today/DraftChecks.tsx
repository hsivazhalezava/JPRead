import type { ReactNode } from 'react';
import type { Draft } from '../../api/types';
import { LevelProblems } from '../../components/LevelProblems';
import { reportVerdict, VerdictChip, type Verdict } from '../../components/VerdictChip';
import type { PipelineNode } from '../../utils/pipeline';
import styles from './DraftChecks.module.css';
import { isReadyForFidelity } from './runPosition';

interface DraftChecksProps {
  drafts: Draft[];
  /** The step the run is at. Undefined between two. */
  at: PipelineNode | undefined;
  /** It stopped there, and does not go on by itself. */
  stopped?: boolean;
}

/** Each draft with the verdicts of its checks, and what they found. */
export const DraftChecks = ({ drafts, at, stopped = false }: DraftChecksProps) => {
  return (
    <ol className={styles.drafts} aria-label="Drafts">
      {drafts.map((draft, i) => {
        const { index, facts, grade, fidelity } = draft;
        const isLast = i === drafts.length - 1; // the others have had their checks
        const verdict = (node: PipelineNode, comes = true): Verdict => {
          if (!isLast || !comes) return 'none';
          if (at === node) return stopped ? 'stopped' : 'checking';
          return stopped ? 'none' : 'waiting';
        };
        const failed = facts?.passed === false || grade?.passed === false;
        const fidelityComes = at === 'fidelity' ? isReadyForFidelity(draft) : !failed;
        return (
          <li key={index}>
            <strong>Draft {index}</strong>
            <Check name="Facts" verdict={facts ? reportVerdict(facts) : verdict('guardrail')}>
              <Problems problems={facts?.problems} />
            </Check>
            <Check name="Level" verdict={grade ? reportVerdict(grade) : verdict('grader')}>
              {grade && grade.problems.length > 0 && <LevelProblems grade={grade} />}
            </Check>
            <Check
              name="Fidelity"
              verdict={fidelity ? reportVerdict(fidelity) : verdict('fidelity', fidelityComes)}
            >
              <Problems problems={fidelity?.problems} />
            </Check>
          </li>
        );
      })}
    </ol>
  );
};

interface CheckProps {
  name: string;
  verdict: Verdict;
  /** What it found. */
  children: ReactNode;
}

const Check = ({ name, verdict, children }: CheckProps) => {
  return (
    <div className={styles.check}>
      <span className={styles.name}>{name}</span>
      <span>
        <VerdictChip verdict={verdict} />
      </span>
      <div className={styles.found}>{children}</div>
    </div>
  );
};

interface ProblemsProps {
  problems: string[] | undefined;
}

const Problems = ({ problems = [] }: ProblemsProps) => {
  if (problems.length === 0) return null;
  return (
    <ul className={styles.problems}>
      {problems.map((problem) => (
        <li key={problem}>{problem}</li>
      ))}
    </ul>
  );
};
