import type { ReactNode } from 'react';
import type { Draft } from '../../api/types';
import { LevelProblems } from '../../components/LevelProblems';
import { reportVerdict, VerdictChip, type Verdict } from '../../components/VerdictChip';
import { isReadyForFidelity, type PipelineNode } from '../../utils/pipeline';
import styles from './DraftChecks.module.css';

interface DraftChecksProps {
  drafts: Draft[];
  /** Undefined between two steps, and for a failed run. */
  currentNode: PipelineNode | undefined;
  isRunStopped?: boolean;
}

/** The drafts of a run, each with its checks and the problems they found. */
export const DraftChecks = ({ drafts, currentNode, isRunStopped = false }: DraftChecksProps) => {
  return (
    <ol className={styles.drafts} aria-label="Drafts">
      {drafts.map((draft, i) => {
        const { index, facts, grade, fidelity } = draft;
        const isLast = i === drafts.length - 1; // only the last draft can have checks to come
        const verdict = (node: PipelineNode, comes = true): Verdict => {
          if (!isLast || !comes) return 'none';
          if (currentNode === node) return isRunStopped ? 'stopped' : 'checking';
          return isRunStopped ? 'none' : 'waiting';
        };
        const failed = facts?.passed === false || grade?.passed === false;
        const fidelityComes = currentNode === 'fidelity' ? isReadyForFidelity(draft) : !failed;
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
  /** The problems it found. */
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
