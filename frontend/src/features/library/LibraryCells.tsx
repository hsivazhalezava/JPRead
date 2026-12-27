import type { ReactNode } from 'react';
import { Link } from 'react-router';
import { shortLevel } from './filters';
import styles from './LibraryPage.module.css';

interface TitleCellProps {
  /** Null if no article was picked. */
  title: string | null;
  to: string;
  /** Labels. */
  children?: ReactNode;
}

/** On one line. The tooltip has the whole title. */
export const TitleCell = ({ title, to, children }: TitleCellProps) => {
  return (
    <td>
      <div className={styles.title}>
        {title === null ? (
          <Link to={to}>No article picked yet</Link>
        ) : (
          <Link to={to} lang="ja" title={title}>
            {title}
          </Link>
        )}
        {children}
      </div>
    </td>
  );
};

interface LevelCellProps {
  /** As from levelOf. Null if there is none. */
  level: string | null;
}

export const LevelCell = ({ level }: LevelCellProps) => {
  if (level === null) return <td>-</td>;
  return (
    <td title={level} aria-label={level} className={styles.level}>
      {shortLevel(level)}
    </td>
  );
};
