import type { ReactNode } from 'react';
import { classNames } from '../../utils/classNames';
import styles from './ViewHeader.module.css';

export interface ViewState {
  sign: string;
  text: string;
  tone: 'ok' | 'warn' | 'bad' | 'accent' | 'neutral';
}

interface ViewHeaderProps {
  title: string;
  state?: ViewState;
  /** On the right. */
  action?: ReactNode;
  /** A line below the title. */
  meta?: ReactNode;
  /** After the state. */
  children?: ReactNode;
}

/** The title of a tab, or of the step selected in the graph. */
export const ViewHeader = ({ title, state, action, meta, children }: ViewHeaderProps) => {
  return (
    <header className={styles.header}>
      <div className={styles.main}>
        <h2>{title}</h2>
        {state && (
          <span className={classNames(styles.state, styles[state.tone])}>
            <span aria-hidden="true">{state.sign} </span>
            {state.text}
          </span>
        )}
        {children}
        {action && <div className={styles.action}>{action}</div>}
      </div>
      {meta && <p className={styles.meta}>{meta}</p>}
    </header>
  );
};
