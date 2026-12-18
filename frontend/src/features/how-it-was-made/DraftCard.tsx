import type { Draft } from '../../api/types';
import { percent } from '../../utils/format';
import { fixedInNext } from './drafts';
import styles from './MakingPage.module.css';

interface DraftCardProps {
  draft: Draft;
  next: Draft | undefined;
}

export const DraftCard = ({ draft, next }: DraftCardProps) => {
  const { grade, facts, fidelity } = draft;
  const fixed = next ? fixedInNext(draft, next) : [];
  return (
    <section aria-label={`Draft ${draft.index}`}>
      <h3>
        Draft {draft.index}
        {draft.chosen && ' (used for the lesson)'}
      </h3>
      <p>Length: {percent(draft.length_ratio)} of the original.</p>
      {draft.topic_words.length > 0 && (
        <p>
          Topic words kept on purpose: <span lang="ja">{draft.topic_words.join('、')}</span>
        </p>
      )}
      <ul>
        <Check name="Fact check" passed={facts?.passed} problems={facts?.problems ?? []} />
        <Check
          name="Level check"
          passed={grade?.passed}
          detail={
            grade
              ? `${draft.verdict ?? ''}; about ${grade.estimated_level ?? 'unknown'}, ` +
                `${percent(grade.coverage)} of words at or below the target`
              : undefined
          }
          problems={grade?.problems ?? []}
          notes={[...(grade?.length_note ? [grade.length_note] : []), ...(grade?.warnings ?? [])]}
        />
        <Check
          name="Fidelity check"
          passed={fidelity?.passed}
          problems={fidelity?.problems ?? []}
        />
      </ul>
      {next && (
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
      )}
      <details>
        <summary>Text of draft {draft.index}</summary>
        <p lang="ja" className={styles.text}>
          {draft.text}
        </p>
      </details>
    </section>
  );
};

interface CheckProps {
  name: string;
  passed: boolean | undefined; // undefined if the check did not run
  detail?: string;
  problems: string[];
  notes?: string[];
}

const Check = ({ name, passed, detail, problems, notes = [] }: CheckProps) => {
  const result = passed === undefined ? 'not run' : passed ? 'passed' : 'failed';
  return (
    <li>
      <strong>
        {name}: {result}
      </strong>
      {detail && ` (${detail})`}
      {(problems.length > 0 || notes.length > 0) && (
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
