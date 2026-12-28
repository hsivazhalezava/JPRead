import { useId } from 'react';
import type { GrammarNote, TextLesson } from '../../api/types';
import { IconButton } from '../../components/IconButton';
import { TabPanel } from '../../components/TabPanel';
import { Tab, TabBar } from '../../components/Tabs';
import { Glossary } from './Glossary';
import { GrammarNotes } from './GrammarNotes';
import styles from './LessonNotes.module.css';
import { CloseIcon } from '../../components/CloseIcon';
import type { KnownNotes } from './useKnownGrammar';
import type { WordLists } from './useWordLists';

export type NotesTab = 'glossary' | 'grammar';

interface LessonNotesProps {
  lesson: TextLesson;
  wordLists: WordLists;
  knownNotes: KnownNotes;
  furigana: boolean;
  tab: NotesTab;
  onTabChange: (tab: NotesTab) => void;
  /** Grammar note to open and scroll to, after a click in a word card. */
  noteRequest: { note: GrammarNote } | null;
  onClose: () => void;
}

/** Side column of the Read step. */
export const LessonNotes = ({
  lesson,
  wordLists,
  knownNotes,
  furigana,
  tab: open,
  onTabChange,
  noteRequest,
  onClose,
}: LessonNotesProps) => {
  const id = useId();
  const tabs = [
    { value: 'glossary', label: 'Glossary', size: lesson.glossary.length },
    { value: 'grammar', label: 'Grammar', size: lesson.grammar_notes.length },
  ] as const;

  return (
    <>
      <div className={styles.tabs}>
        {/* Not a TabList: Left and Right belong to the player here. */}
        <TabBar role="tablist" aria-label="Notes">
          {tabs.map(({ value, label, size }) => (
            <Tab
              key={value}
              role="tab"
              id={`${id}-${value}`}
              aria-selected={value === open}
              aria-controls={`${id}-panel`}
              onClick={() => onTabChange(value)}
            >
              {label} <span className={styles.size}>{size}</span>
            </Tab>
          ))}
        </TabBar>
        <IconButton
          variant="quiet"
          size="small"
          label="Hide glossary and grammar"
          onClick={onClose}
        >
          <CloseIcon />
        </IconButton>
      </div>
      {/* The key makes each tab start at the top. */}
      <TabPanel key={open} id={id} open={open} scroll className={styles.panel}>
        {open === 'glossary' ? (
          <Glossary
            items={lesson.glossary}
            targetLevel={lesson.target_level}
            wordLists={wordLists}
          />
        ) : (
          <GrammarNotes
            notes={lesson.grammar_notes}
            sentences={lesson.sentences}
            furigana={furigana}
            knownNotes={knownNotes}
            request={noteRequest}
          />
        )}
      </TabPanel>
    </>
  );
};
