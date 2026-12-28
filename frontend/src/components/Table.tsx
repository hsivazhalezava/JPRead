import type { ReactNode } from 'react';
import { classNames } from '../utils/classNames';
import styles from './Table.module.css';

interface TableProps {
  /** Takes the widths from the header cells, so the columns do not move when the rows change. */
  fixedColumnWidths?: boolean;
  compact?: boolean;
  children: ReactNode;
}

export const Table = ({ fixedColumnWidths = false, compact = false, children }: TableProps) => {
  return (
    <table
      className={classNames(
        styles.table,
        fixedColumnWidths && styles.fixed,
        compact && styles.compact,
      )}
    >
      {children}
    </table>
  );
};
