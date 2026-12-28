import type { ReactNode } from 'react';

interface TabPanelProps {
  /** Same as the id of its TabList. */
  id: string;
  open: string;
  /** Set to 0 if the panel scrolls but has nothing to focus. The keyboard cannot scroll it otherwise. */
  tabIndex?: number;
  className?: string;
  children: ReactNode;
}

/** Pass the open tab as `key` if the panel scrolls, so that each tab starts at the top. */
export const TabPanel = ({ id, open, tabIndex, className, children }: TabPanelProps) => {
  return (
    <div
      role="tabpanel"
      id={`${id}-panel`}
      aria-labelledby={`${id}-${open}`}
      tabIndex={tabIndex}
      className={className}
    >
      {children}
    </div>
  );
};
