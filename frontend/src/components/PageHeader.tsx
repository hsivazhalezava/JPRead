import type { ReactNode } from 'react';
import styles from './PageHeader.module.css';

interface PageHeaderProps {
  title: string;
  /** Beside the title, such as a count. */
  note?: ReactNode;
  /** Buttons at the other end. */
  children?: ReactNode;
}

export const PageHeader = ({ title, note, children }: PageHeaderProps) => {
  return (
    <header className={styles.header}>
      <h1>{title}</h1>
      {note && <p className={styles.note}>{note}</p>}
      {children && <div className={styles.actions}>{children}</div>}
    </header>
  );
};
