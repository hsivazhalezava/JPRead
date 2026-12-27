import type { GradeReport } from '../api/types';
import { Chip } from './Chip';
import styles from './LevelProblems.module.css';

interface LevelProblemsProps {
  grade: Pick<GradeReport, 'problems' | 'offending_grammar'>;
}

/** The problem also quotes every phrase, for the model. They are listed apart here. */
const withoutPhrases = (problem: string): string => {
  return problem.replace(/ of: ".*$/s, ' of these.').replace(/: ".*$/s, '.');
};

/** Why a draft failed the level check, with each grammar pattern apart. */
export const LevelProblems = ({ grade }: LevelProblemsProps) => {
  const { problems, offending_grammar: grammar } = grade;
  return (
    <>
      {problems.map((problem) => (
        <p key={problem} className={styles.problem}>
          {grammar.length > 0 ? withoutPhrases(problem) : problem}
        </p>
      ))}
      {grammar.length > 0 && (
        <ul aria-label="Grammar to rewrite" className={styles.grammar}>
          {grammar.map(({ phrase, pattern, level, suggestion }) => (
            <li key={pattern + phrase}>
              <dl>
                <dt>Phrase</dt>
                <dd lang="ja">{phrase}</dd>
                <dt>Pattern</dt>
                <dd>
                  <span lang="ja">{pattern}</span> <Chip tone="warn">about {level}</Chip>
                </dd>
                <dt>Suggestion</dt>
                <dd lang="ja">{suggestion}</dd>
              </dl>
            </li>
          ))}
        </ul>
      )}
    </>
  );
};
