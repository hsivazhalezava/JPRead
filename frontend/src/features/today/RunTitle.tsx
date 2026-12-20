import { Source, type Making, type Run } from '../../api/types';
import { formatDay, runSourceLabel } from '../../utils/format';
import styles from './Today.module.css';

interface RunTitleProps {
  run: Pick<Run, 'lesson_date' | 'source' | 'target_level'>;
  title: string;
  /** Null until it is picked. */
  article: Making['article'];
}

export const RunTitle = ({ run, title, article }: RunTitleProps) => {
  const about = ['Today', formatDay(run.lesson_date), runSourceLabel(run.source)];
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
