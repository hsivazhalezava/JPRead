import type { ReactNode } from 'react';
import { classNames } from '../utils/classNames';
import styles from './Table.module.css';

interface TableProps {
  /** The widths come from the header cells, so that they stay when the rows change. */
  fixed?: boolean;
  children: ReactNode;
}

export const Table = ({ fixed = false, children }: TableProps) => {
  return <table className={classNames(styles.table, fixed && styles.fixed)}>{children}</table>;
};
