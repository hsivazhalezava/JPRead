import type { ReactNode } from 'react';
import styles from './WordsPage.module.css';

interface NoEntriesProps {
  title: string;
  /** How to get some. */
  children: ReactNode;
}

/** A list with nothing in it yet. */
export const NoEntries = ({ title, children }: NoEntriesProps) => {
  return (
    <section className={styles.empty}>
      <h2>{title}</h2>
      <p>{children}</p>
    </section>
  );
};
