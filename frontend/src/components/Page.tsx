import type { ReactNode } from 'react';
import { classNames } from '../utils/classNames';
import styles from './Page.module.css';

interface PageProps {
  wide?: boolean | undefined;
  children: ReactNode;
}

/** A screen that scrolls with the window. A lesson has LessonFrame, which fills it. */
export const Page = ({ wide = false, children }: PageProps) => {
  return <div className={classNames(styles.page, wide && styles.wide)}>{children}</div>;
};
