import { Source, type Making, type Run } from '../../api/types';
import { formatDate, formatDay, runSourceLabel } from '../../utils/format';
import styles from './Today.module.css';

interface RunTitleProps {
  run: Pick<Run, 'lesson_date' | 'source' | 'target_level' | 'is_remake' | 'remade_from_date'>;
  title: string;
  /** Null until it is picked. */
  article: Making['article'];
}

export const RunTitle = ({ run, title, article }: RunTitleProps) => {
  const oldDate = run.remade_from_date;
  const remake = `Remake${oldDate ? ` of the lesson of ${formatDate(oldDate)}` : ''}`;
  const about = run.is_remake ? [remake] : ['Today', formatDay(run.lesson_date)];
  about.push(runSourceLabel(run.source));
  if (run.source !== Source.TADOKU) about.push(run.target_level);
  return (
    <>
      <p className={styles.meta}>{about.join(' · ')}</p>
      <h1 className={styles.heading}>{title}</h1>
      {article && (
        <p lang="ja" className={styles.article}>
          {article.title}
        </p>
      )}
    </>
  );
};
