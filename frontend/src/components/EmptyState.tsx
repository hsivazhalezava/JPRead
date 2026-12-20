import type { ReactNode } from 'react';
import styles from './EmptyState.module.css';

interface EmptyStateProps {
  title: string;
  children: ReactNode;
  /** A picture of what will be here. Not read out. */
  preview: ReactNode;
}

export const EmptyState = ({ title, children, preview }: EmptyStateProps) => {
  return (
    <section className={styles.empty}>
      <div>
        <h2 className={styles.title}>{title}</h2>
        {children}
      </div>
      <div aria-hidden="true" className={styles.preview}>
        {preview}
      </div>
    </section>
  );
};
