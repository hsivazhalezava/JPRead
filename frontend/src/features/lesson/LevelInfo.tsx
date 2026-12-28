import { Fragment } from 'react';
import { apiPaths } from '../../api/paths';
import type { GradeReport, Making, TextLesson } from '../../api/types';
import { Chip } from '../../components/Chip';
import { ErrorText } from '../../components/ErrorText';
import { Notice } from '../../components/Notice';
import { Popover } from '../../components/Popover';
import styles from './LessonHeader.module.css';
import { useGet } from '../../hooks/useGet';
import { count, joinWords, percent } from '../../utils/format';
import { isAbove, withLevel } from '../../utils/levels';

interface LevelInfoProps {
  lesson: Pick<TextLesson, 'id' | 'target_level' | 'estimated_level'>;
}

export const LevelInfo = ({ lesson }: LevelInfoProps) => {
  const level = lesson.estimated_level
    ? `about ${lesson.estimated_level}`
    : `aimed at ${lesson.target_level}`;
  return (
    <>
      <Chip>{level}</Chip>
      <Popover text="Why?" label={`Why ${level}?`} buttonClassName={styles.why}>
        <p>
          <strong>An estimate, not an official JLPT level.</strong> The target was{' '}
          {lesson.target_level}.
        </p>
        <Reasons lesson={lesson} />
      </Popover>
    </>
  );
};

const Reasons = ({ lesson }: LevelInfoProps) => {
  const { data, error } = useGet<Making>(apiPaths.making(lesson.id));
  if (error) return <ErrorText error={error} />;
  if (!data) return <p role="status">Loading...</p>;
  const grade = data.drafts.find((draft) => draft.chosen)?.grade;
  if (!grade) return <p>No level check is stored for this lesson.</p>;
  return <GradeReasons grade={grade} level={lesson.target_level} />;
};

interface GradeReasonsProps {
  grade: GradeReport;
  level: string;
}

const GradeReasons = ({ grade, level }: GradeReasonsProps) => {
  return (
    <>
      <HarderForOthers grade={grade} level={level} />
      <ReasonList grade={grade} level={level} />
    </>
  );
};

/** Why a text can pass although its estimated level, which ignores what the learner knows, is
 *  above the target. */
const HarderForOthers = ({ grade, level }: GradeReasonsProps) => {
  const { passed, estimated_level: estimate, known_words, known_grammar } = grade;
  const known = known_words.length + known_grammar.length > 0;
  if (!passed || !known || estimate === null || !isAbove(estimate, level)) return null;
  return (
    <Notice tone="ok">
      For most learners this text is about {estimate}. It passed the check for {level}, where what
      you already know does not count.
    </Notice>
  );
};

const ReasonList = ({ grade, level }: GradeReasonsProps) => {
  const above = grade.words_above.map(withLevel);
  return (
    <ul>
      <li>
        {percent(grade.coverage)} of the words with a JLPT level are at {level} or below.
      </li>
      {above.length > 0 && (
        <li>
          {count(above.length, 'word')} above {level}: <span lang="ja">{joinWords(above)}</span>
        </li>
      )}
      {grade.unlisted_words.length > 0 && (
        <li>
          {count(grade.unlisted_words.length, 'word')} not in the JLPT word list:{' '}
          <span lang="ja">{joinWords(grade.unlisted_words)}</span>
        </li>
      )}
      {[...grade.offending_grammar, ...grade.next_level_grammar].map((issue) => (
        <li key={issue.phrase}>
          Grammar of about {issue.level}: <span lang="ja">{issue.pattern}</span>
        </li>
      ))}
      <NotCounted grade={grade} />
    </ul>
  );
};

/** What the learner knows. */
const NotCounted = ({ grade }: Pick<GradeReasonsProps, 'grade'>) => {
  const groups = [
    { kind: 'words', items: grade.known_words.map(withLevel) },
    { kind: 'grammar', items: grade.known_grammar.map((issue) => issue.pattern) },
  ].filter(({ items }) => items.length > 0);
  if (groups.length === 0) return null;
  return (
    <li>
      Not counted, because you know them:{' '}
      {groups.map(({ kind, items }, i) => (
        <Fragment key={kind}>
          {i > 0 && ', '}
          <span lang="ja">{joinWords(items)}</span> ({kind})
        </Fragment>
      ))}
    </li>
  );
};
