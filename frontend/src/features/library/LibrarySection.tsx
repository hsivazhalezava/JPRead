import type { ReactNode } from 'react';
import { Disclosure } from '../../components/Disclosure';
import styles from './LibraryPage.module.css';

interface LibrarySectionProps {
  title: string;
  /** How many lessons it has, on all pages. */
  total: number;
  note?: string;
  /** At first. The learner can open and collapse it. */
  open?: boolean;
  children: ReactNode;
}

export const LibrarySection = ({
  title,
  total,
  note,
  open = true,
  children,
}: LibrarySectionProps) => {
  return (
    <Disclosure
      open={open}
      className={styles.section}
      summary={
        <>
          <svg viewBox="0 0 24 24" aria-hidden="true" className={styles.arrow}>
            <path d="M6 9l6 6 6-6" />
          </svg>
          <h2>
            {title} <span className={styles.count}>{total}</span>
          </h2>
        </>
      }
    >
      {note && <p className={styles.sectionNote}>{note}</p>}
      {children}
    </Disclosure>
  );
};
