import { useId, useState, type ReactNode } from 'react';
import type { Making } from '../../api/types';
import { TabList } from '../../components/TabList';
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

/** The drafts, and the original beside the final text, one per tab. */
export const MakingTexts = ({ making, sourceText }: MakingTextsProps) => {
  const [wanted, setWanted] = useState<string | null>(null);
  const id = useId();
  const tabs = tabsOf(making, sourceText);
  const open = tabs.find((tab) => tab.id === wanted) ?? tabs[0];
  if (!open) return null;

  return (
    <>
      <div className={styles.tabs}>
        <TabList
          id={id}
          label="Texts"
          tabs={tabs.map((tab) => ({ value: tab.id, label: <TabLabel tab={tab} /> }))}
          open={open.id}
          onOpen={setWanted}
        />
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

interface TabLabelProps {
  tab: TextTab;
}

const TabLabel = ({ tab: { label, result } }: TabLabelProps) => {
  return (
    <>
      {label}
      {result && (
        <>
          {' '}
          <span className={styles[result.tone]}>{result.text}</span>
        </>
      )}
    </>
  );
};
