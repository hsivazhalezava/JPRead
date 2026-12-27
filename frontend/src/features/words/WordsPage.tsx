import { useId, useState } from 'react';
import { PageHeader } from '../../components/PageHeader';
import { TabList } from '../../components/TabList';
import { KnownGrammarList } from './KnownGrammarList';
import { KnownWordList } from './KnownWordList';
import { SavedWordList } from './SavedWordList';
import styles from './WordsPage.module.css';

const TABS = [
  { value: 'words', label: 'Saved words' },
  { value: 'known', label: 'Known words' },
  { value: 'grammar', label: 'Known grammar' },
] as const;
type Tab = (typeof TABS)[number]['value'];

const LISTS = { words: SavedWordList, known: KnownWordList, grammar: KnownGrammarList };

export const WordsPage = () => {
  const [open, setOpen] = useState<Tab>('words');
  const id = useId();
  const List = LISTS[open];
  return (
    <>
      <PageHeader title="Words & Grammar" />
      <TabList id={id} label="Lists" tabs={TABS} open={open} onOpen={setOpen} />
      <div
        role="tabpanel"
        id={`${id}-panel`}
        aria-labelledby={`${id}-${open}`}
        className={styles.panel}
      >
        <List />
      </div>
    </>
  );
};
