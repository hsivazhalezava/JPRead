import type { ComponentProps, ReactNode } from 'react';
import { classNames } from '../utils/classNames';
import styles from './Disclosure.module.css';

interface DisclosureProps extends ComponentProps<'details'> {
  summary: ReactNode;
}

export const Disclosure = ({ summary, className, children, ...rest }: DisclosureProps) => {
  return (
    <details className={classNames(styles.disclosure, className)} {...rest}>
      <summary className={styles.summary}>{summary}</summary>
      {children}
    </details>
  );
};
