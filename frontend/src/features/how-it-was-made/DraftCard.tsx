import type { Draft, GradeReport } from '../../api/types';
import { Disclosure } from '../../components/Disclosure';
import { joinWords, percent } from '../../utils/format';
import { fixedInNext } from './drafts';
import styles from './MakingPage.module.css';

interface DraftCardProps {
  draft: Draft;
  next: Draft | undefined;
}

export const DraftCard = ({ draft, next }: DraftCardProps) => {
  const { grade, facts, fidelity } = draft;
  return (
    <section aria-label={`Draft ${draft.index}`}>
      <h3>
        Draft {draft.index}
        {draft.chosen && ' (used for the lesson)'}
      </h3>
      <p>Length: {percent(draft.length_ratio)} of the original.</p>
      {draft.topic_words.length > 0 && (
        <p>
          Topic words kept on purpose: <span lang="ja">{joinWords(draft.topic_words)}</span>
        </p>
      )}
      <ul>
        <Check name="Fact check" report={facts} />
        <Check
          name="Level check"
          report={grade}
          detail={grade ? levelDetail(grade, draft.verdict) : undefined}
          notes={grade ? levelNotes(grade) : undefined}
        />
        <Check name="Fidelity check" report={fidelity} />
      </ul>
      {next && <Fixed draft={draft} next={next} />}
      <Disclosure summary={`Text of draft ${draft.index}`}>
        <p lang="ja" className={styles.text}>
          {draft.text}
        </p>
      </Disclosure>
    </section>
  );
};

const levelDetail = (grade: GradeReport, verdict: string | null): string => {
  const level = grade.estimated_level ?? 'unknown';
  const coverage = percent(grade.coverage);
  return `${verdict ?? ''}; about ${level}, ${coverage} of words at or below the target`;
};

const levelNotes = (grade: GradeReport): string[] => {
  return grade.length_note ? [grade.length_note, ...grade.warnings] : grade.warnings;
};

interface CheckReport {
  passed: boolean;
  problems: string[];
}

interface CheckProps {
  name: string;
  report: CheckReport | null; // null if the check did not run
  detail?: string;
  notes?: string[];
}

const resultOf = (report: CheckReport | null): string => {
  if (!report) return 'not run';
  return report.passed ? 'passed' : 'failed';
};

const Check = ({ name, report, detail, notes = [] }: CheckProps) => {
  const problems = report?.problems ?? [];
  return (
    <li>
      <strong>
        {name}: {resultOf(report)}
      </strong>
      {detail && ` (${detail})`}
      {problems.length + notes.length > 0 && (
        <ul>
          {problems.map((problem) => (
            <li key={problem}>{problem}</li>
          ))}
          {notes.map((note) => (
            <li key={note}>Note: {note}</li>
          ))}
        </ul>
      )}
    </li>
  );
};

interface FixedProps {
  draft: Draft;
  next: Draft;
}

const Fixed = ({ draft, next }: FixedProps) => {
  const fixed = fixedInNext(draft, next);
  return (
    <>
      <h4>Fixed in draft {next.index}</h4>
      {fixed.length > 0 ? (
        <ul>
          {fixed.map((item) => (
            <li key={item}>{item}</li>
          ))}
        </ul>
      ) : (
        <p>None of the reported problems, as far as the checks show.</p>
      )}
    </>
  );
};
