import type { ComponentProps } from 'react';
import styles from './Tabs.module.css';

/**
 * Only the look. The caller gives the roles: steps are a nav with aria-current="step", tabs are
 * role="tablist" and role="tab" with aria-selected.
 */
export const TabBar = (props: Omit<ComponentProps<'div'>, 'className'>) => {
  return <div className={styles.bar} {...props} />;
};

export const Tab = (props: Omit<ComponentProps<'button'>, 'className' | 'type'>) => {
  return <button type="button" className={styles.tab} {...props} />;
};
