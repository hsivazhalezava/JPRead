import { useId, useRef, useState, type KeyboardEvent, type ReactNode } from 'react';
import type { Making } from '../../api/types';
import { Tab, TabBar } from '../../components/Tabs';
import { Comparison } from './Comparison';
import { DraftPanel } from './DraftPanel';
import { draftResult, type DraftResult } from './drafts';
import styles from './MakingTexts.module.css';

interface TextTab {
  id: string;
  label: string;
  result?: DraftResult;
  content: ReactNode;
}

interface MakingTextsProps {
  making: Making;
  sourceText: string;
}

const sourceTab = ({ run, drafts }: Making, sourceText: string): TextTab => {
  const final = drafts.find((draft) => draft.chosen);
  if (final) {
    const content = <Comparison source={run.source} original={sourceText} final={final} />;
    return { id: 'source', label: 'Original and final', content };
  }
  const isFinal = run.target_level === 'N1';
  return {
    id: 'source',
    label: isFinal ? 'Text' : 'Original',
    content: (
      <>
        <p className={styles.note}>
          {isFinal
            ? 'N1 lessons use the original text as it is.'
            : 'No draft has been chosen for a lesson.'}
        </p>
        <p lang="ja" className={styles.text}>
          {sourceText}
        </p>
      </>
    ),
  };
};

const tabsOf = (making: Making, sourceText: string): TextTab[] => {
  const { drafts, run } = making;
  return [
    ...drafts.map((draft, i) => ({
      id: `draft-${draft.index}`,
      label: `Draft ${draft.index}`,
      result: draftResult(draft),
      content: <DraftPanel draft={draft} next={drafts[i + 1]} level={run.target_level} />,
    })),
    sourceTab(making, sourceText),
  ];
};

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

/** The drafts, and the original beside the final text, one per tab. */
export const MakingTexts = ({ making, sourceText }: MakingTextsProps) => {
  const [position, setPosition] = useState(0);
  const bar = useRef<HTMLDivElement>(null);
  const id = useId();
  const tabs = tabsOf(making, sourceText);
  const open = tabs[position];
  if (!open) return null;

  const onKeyDown = (event: KeyboardEvent) => {
    const target = keyTarget(event.key, position, tabs.length);
    if (target === undefined || event.ctrlKey || event.metaKey || event.altKey) return;
    event.preventDefault();
    setPosition(target);
    const tab = bar.current?.querySelectorAll('[role="tab"]')[target];
    if (tab instanceof HTMLElement) tab.focus();
  };

  return (
    <>
      <div className={styles.tabs}>
        <TabBar ref={bar} role="tablist" aria-label="Texts" onKeyDown={onKeyDown}>
          {tabs.map((tab, i) => (
            <Tab
              key={tab.id}
              role="tab"
              id={`${id}-${tab.id}`}
              aria-selected={i === position}
              aria-controls={`${id}-panel`}
              tabIndex={i === position ? 0 : -1}
              onClick={() => setPosition(i)}
            >
              {tab.label}
              {tab.result && (
                <>
                  {' '}
                  <span className={styles[tab.result.tone]}>{tab.result.text}</span>
                </>
              )}
            </Tab>
          ))}
        </TabBar>
      </div>
      {/* The key starts each text at its top. With tabIndex, the keyboard can scroll it. */}
      <div
        key={open.id}
        role="tabpanel"
        id={`${id}-panel`}
        aria-labelledby={`${id}-${open.id}`}
        tabIndex={0}
        className={styles.panel}
      >
        {open.content}
      </div>
    </>
  );
};
