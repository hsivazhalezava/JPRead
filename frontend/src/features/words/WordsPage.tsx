import { useId, useState } from 'react';
import { PageHeader } from '../../components/PageHeader';
import { Tab, TabBar } from '../../components/Tabs';
import { KnownGrammarList } from './KnownGrammarList';
import { SavedWordList } from './SavedWordList';
import styles from './WordsPage.module.css';

const TABS = [
  { value: 'words', label: 'Saved words', List: SavedWordList },
  { value: 'grammar', label: 'Known grammar', List: KnownGrammarList },
] as const;

export const WordsPage = () => {
  const [open, setOpen] = useState<(typeof TABS)[number]>(TABS[0]);
  const id = useId();
  return (
    <>
      <PageHeader title="Words & Grammar" />
      <TabBar role="tablist" aria-label="Lists">
        {TABS.map((tab) => (
          <Tab
            key={tab.value}
            role="tab"
            id={`${id}-${tab.value}`}
            aria-selected={tab === open}
            aria-controls={`${id}-panel`}
            onClick={() => setOpen(tab)}
          >
            {tab.label}
          </Tab>
        ))}
      </TabBar>
      <div
        role="tabpanel"
        id={`${id}-panel`}
        aria-labelledby={`${id}-${open.value}`}
        className={styles.panel}
      >
        <open.List />
      </div>
    </>
  );
};
