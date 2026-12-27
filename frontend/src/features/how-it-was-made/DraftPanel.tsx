import type { Draft, GradeReport } from '../../api/types';
import { reportVerdict, VerdictChip } from '../../components/VerdictChip';
import { joinWords, percent } from '../../utils/format';
import { withLevel } from '../../utils/levels';
import { markProblems } from './draftMarks';
import styles from './DraftPanel.module.css';
import { fixedInNext } from './drafts';

interface DraftPanelProps {
  draft: Draft;
  next: Draft | undefined;
  level: string;
}

/** The text of a draft, with what its checks found beside it. */
export const DraftPanel = ({ draft, next, level }: DraftPanelProps) => {
  const { grade, facts, fidelity } = draft;
  return (
    <div className={styles.draft}>
      <DraftText draft={draft} />
      <aside aria-label={`Checks of draft ${draft.index}`} className={styles.checks}>
        {draft.chosen && <p>{usedBecause(draft)}</p>}
        <Check name="Facts" report={facts} />
        <Check
          name="Level"
          report={grade}
          detail={grade ? levelDetail(grade, level) : undefined}
          notes={grade ? levelNotes(grade) : undefined}
        />
        <Check name="Fidelity" report={fidelity} />
        {next && <Fixed draft={draft} next={next} />}
        <p className={styles.muted}>
          Length: {percent(draft.length_ratio)} of the original.
          {draft.topic_words.length > 0 && (
            <>
              {' '}
              Topic words kept on purpose: <span lang="ja">{joinWords(draft.topic_words)}</span>
            </>
          )}
        </p>
      </aside>
    </div>
  );
};

const usedBecause = ({ grade }: Draft): string => {
  if (grade?.passed === false) {
    return 'Used for the lesson. No draft passed every check, but this one keeps the meaning of the original.';
  }
  return 'Used for the lesson.';
};

interface DraftTextProps {
  draft: Draft;
}

const DraftText = ({ draft }: DraftTextProps) => {
  const { parts, missing } = markProblems(draft);
  return (
    <div>
      {parts.some((part) => part.marked) && (
        <p className={styles.muted}>Underlined: what the checks found.</p>
      )}
      {missing.length > 0 && (
        <p className={styles.muted}>
          Also found, but not in the text in these words:{' '}
          <span lang="ja">{joinWords(missing)}</span>
        </p>
      )}
      <p lang="ja" className={styles.text}>
        {parts.map((part, i) => (part.marked ? <mark key={i}>{part.text}</mark> : part.text))}
      </p>
    </div>
  );
};

const levelDetail = (grade: GradeReport, level: string): string => {
  const about = grade.estimated_level ? `About ${grade.estimated_level}. ` : '';
  return `${about}${percent(grade.coverage)} of the words with a JLPT level are at ${level} or below.`;
};

const levelNotes = (grade: GradeReport): string[] => {
  const allowed = joinWords(grade.next_level_grammar.map((issue) => issue.pattern));
  const knownWords = joinWords(grade.known_words.map(withLevel));
  const knownGrammar = joinWords(grade.known_grammar.map((issue) => issue.pattern));
  return [
    ...(grade.length_note ? [grade.length_note] : []),
    ...(allowed ? [`Grammar one level above, within the limit: ${allowed}`] : []),
    ...(knownWords ? [`Words you know, not counted: ${knownWords}`] : []),
    ...(knownGrammar ? [`Grammar you know, not counted: ${knownGrammar}`] : []),
    ...grade.warnings,
  ];
};

interface CheckProps {
  name: string;
  report: { passed: boolean; problems: string[] } | null; // null if none is stored
  detail?: string | undefined;
  notes?: string[] | undefined;
}

const Check = ({ name, report, detail, notes = [] }: CheckProps) => {
  const problems = report?.problems ?? [];
  return (
    <section aria-label={name} className={styles.check}>
      <h3>
        {name} <VerdictChip verdict={reportVerdict(report)} />
      </h3>
      {detail && <p>{detail}</p>}
      {problems.length + notes.length > 0 && (
        <ul>
          {problems.map((problem) => (
            <li key={problem}>{problem}</li>
          ))}
          {notes.map((note) => (
            <li key={note} className={styles.muted}>
              Note: {note}
            </li>
          ))}
        </ul>
      )}
    </section>
  );
};

interface FixedProps {
  draft: Draft;
  next: Draft;
}

const Fixed = ({ draft, next }: FixedProps) => {
  const fixed = fixedInNext(draft, next);
  return (
    <section aria-label={`Fixed in draft ${next.index}`} className={styles.check}>
      <h3>Fixed in draft {next.index}</h3>
      {fixed.length > 0 ? (
        <ul>
          {fixed.map((item) => (
            <li key={item}>{item}</li>
          ))}
        </ul>
      ) : (
        <p>None of the reported problems, as far as the checks show.</p>
      )}
    </section>
  );
};
