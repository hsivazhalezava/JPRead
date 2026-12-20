import type { Draft } from '../../api/types';
import { Chip, type ChipTone } from '../../components/Chip';
import styles from './DraftChecks.module.css';

type Verdict = 'passed' | 'failed' | 'checking' | 'waiting' | 'none';

const VERDICTS: Record<Verdict, { name: string; tone: ChipTone }> = {
  passed: { name: '✓ Passed', tone: 'ok' },
  failed: { name: '✗ Failed', tone: 'bad' },
  checking: { name: '… Checking', tone: 'neutral' },
  waiting: { name: 'Waiting', tone: 'neutral' },
  none: { name: 'Not checked', tone: 'neutral' },
};

interface DraftChecksProps {
  drafts: Draft[];
  /** The node that is running, if any. */
  active?: string | undefined;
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
  node: string;
  active?: string | undefined;
}

const verdictOf = ({ report, node, active }: CheckProps): Verdict => {
  if (report) return report.passed ? 'passed' : 'failed';
  if (active === undefined) return 'none';
  return active === node ? 'checking' : 'waiting';
};

const Check = (props: CheckProps) => {
  const { name, report } = props;
  const verdict = VERDICTS[verdictOf(props)];
  return (
    <div className={styles.check}>
      <span className={styles.name}>{name}</span>
      <span>
        <Chip tone={verdict.tone}>{verdict.name}</Chip>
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
