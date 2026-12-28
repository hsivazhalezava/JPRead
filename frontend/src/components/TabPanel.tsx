import type { ReactNode } from 'react';
import { classNames } from '../utils/classNames';
import styles from './TabPanel.module.css';

interface TabPanelProps {
  /** Same as the id of its TabList. */
  id: string;
  open: string;
  /** Takes the height left in a flex column, and scrolls on its own. */
  scroll?: boolean;
  /** Set to 0 if the panel scrolls but has nothing to focus. The keyboard cannot scroll it otherwise. */
  tabIndex?: number;
  className?: string;
  children: ReactNode;
}

/** Pass the open tab as `key` if the panel scrolls, so that each tab starts at the top. */
export const TabPanel = ({
  id,
  open,
  scroll = false,
  tabIndex,
  className,
  children,
}: TabPanelProps) => {
  return (
    <div
      role="tabpanel"
      id={`${id}-panel`}
      aria-labelledby={`${id}-${open}`}
      tabIndex={tabIndex}
      className={classNames(scroll && styles.scroll, className)}
    >
      {children}
    </div>
  );
};
