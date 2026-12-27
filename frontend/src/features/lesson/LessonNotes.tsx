import { useId } from 'react';
import type { GrammarNote, TextLesson } from '../../api/types';
import { IconButton } from '../../components/IconButton';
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
  /** The grammar note to open and move to. */
  noteRequest: { note: GrammarNote } | null;
  onClose: () => void;
}

/** The side column of Read. */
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
        {/* Both tabs can be reached with Tab: Left and Right belong to the player. */}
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
        <IconButton quiet label="Hide glossary and grammar" onClick={onClose}>
          <CloseIcon />
        </IconButton>
      </div>
      {/* The key starts the other list at its top. */}
      <div
        key={open}
        role="tabpanel"
        id={`${id}-panel`}
        aria-labelledby={`${id}-${open}`}
        className={styles.panel}
      >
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
      </div>
    </>
  );
};
