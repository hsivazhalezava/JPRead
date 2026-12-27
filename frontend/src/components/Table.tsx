import type { ReactNode } from 'react';
import { classNames } from '../utils/classNames';
import styles from './Table.module.css';

interface TableProps {
  /** The widths come from the header cells, so that they stay when the rows change. */
  fixed?: boolean;
  /** Less room above and below, for a long list. */
  compact?: boolean;
  children: ReactNode;
}

export const Table = ({ fixed = false, compact = false, children }: TableProps) => {
  return (
    <table className={classNames(styles.table, fixed && styles.fixed, compact && styles.compact)}>
      {children}
    </table>
  );
};
