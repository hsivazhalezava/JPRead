import type { Draft } from '../../api/types';
import type { PipelineNode } from '../../utils/pipeline';
import { reportVerdict, VerdictChip, type Verdict } from '../../components/VerdictChip';
import styles from './DraftChecks.module.css';

interface DraftChecksProps {
  drafts: Draft[];
  /** While a run is going: the running node, or 'none' between two. */
  active?: PipelineNode | 'none' | undefined;
}

/** Each draft with the verdicts of its checks, and what they found. */
export const DraftChecks = ({ drafts, active }: DraftChecksProps) => {
  return (
    <ol className={styles.drafts} aria-label="Drafts">
      {drafts.map((draft, i) => {
        const running = i === drafts.length - 1 ? active : undefined; // only the last is checked
        return (
          <li key={draft.index}>
            <strong>Draft {draft.index}</strong>
            <Check name="Facts" report={draft.facts} node="guardrail" active={running} />
            <Check name="Level" report={draft.grade} node="grader" active={running} />
            {/* Runs last, and for one draft only, which may be an earlier one. */}
            {draft.fidelity && <Check name="Fidelity" report={draft.fidelity} node="fidelity" />}
          </li>
        );
      })}
    </ol>
  );
};

interface CheckProps {
  name: string;
  report: { passed: boolean; problems: string[] } | null;
  node: PipelineNode;
  active?: PipelineNode | 'none' | undefined;
}

const verdictOf = ({ report, node, active }: CheckProps): Verdict => {
  if (report || active === undefined) return reportVerdict(report);
  return active === node ? 'checking' : 'waiting';
};

const Check = (props: CheckProps) => {
  const { name, report } = props;
  return (
    <div className={styles.check}>
      <span className={styles.name}>{name}</span>
      <span>
        <VerdictChip verdict={verdictOf(props)} />
      </span>
      {report && report.problems.length > 0 && (
        <ul className={styles.problems}>
          {report.problems.map((problem) => (
            <li key={problem}>{problem}</li>
          ))}
        </ul>
      )}
    </div>
  );
};
