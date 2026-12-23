import { useRef, type KeyboardEvent, type ReactNode } from 'react';
import { Tab, TabBar } from './Tabs';

export interface TabItem<T extends string> {
  value: T;
  label: ReactNode;
}

interface TabListProps<T extends string> {
  /** The panel needs the id `{id}-panel`, and aria-labelledby `{id}-{value}`. */
  id: string;
  label: string;
  tabs: readonly TabItem<T>[];
  open: T;
  onOpen: (value: T) => void;
}

/** Where a key of a tab list leads. Undefined for any other key. */
const keyTarget = (key: string, position: number, size: number): number | undefined => {
  switch (key) {
    case 'ArrowLeft':
      return (position - 1 + size) % size;
    case 'ArrowRight':
      return (position + 1) % size;
    case 'Home':
      return 0;
    case 'End':
      return size - 1;
    default:
      return undefined;
  }
};

/** Tabs that the arrow keys, Home and End move between. Not beside a player, which uses them. */
export const TabList = <T extends string>({ id, label, tabs, open, onOpen }: TabListProps<T>) => {
  const bar = useRef<HTMLDivElement>(null);
  const position = tabs.findIndex(({ value }) => value === open);

  const onKeyDown = (event: KeyboardEvent) => {
    const target = keyTarget(event.key, position, tabs.length);
    const tab = target === undefined ? undefined : tabs[target];
    if (target === undefined || !tab || event.ctrlKey || event.metaKey || event.altKey) return;
    event.preventDefault();
    onOpen(tab.value);
    const button = bar.current?.querySelectorAll('[role="tab"]')[target];
    if (button instanceof HTMLElement) button.focus();
  };

  return (
    <TabBar ref={bar} role="tablist" aria-label={label} onKeyDown={onKeyDown}>
      {tabs.map((tab) => (
        <Tab
          key={tab.value}
          role="tab"
          id={`${id}-${tab.value}`}
          aria-selected={tab.value === open}
          aria-controls={`${id}-panel`}
          tabIndex={tab.value === open ? 0 : -1}
          onClick={() => onOpen(tab.value)}
        >
          {tab.label}
        </Tab>
      ))}
    </TabBar>
  );
};
