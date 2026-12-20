import { useId, useState } from 'react';
import type { TextLesson } from '../../api/types';
import { IconButton } from '../../components/IconButton';
import { Tab, TabBar } from '../../components/Tabs';
import { Glossary } from './Glossary';
import { GrammarNotes } from './GrammarNotes';
import styles from './LessonNotes.module.css';
import { CloseIcon } from './PlayerIcons';
import type { SavedWords } from './useSavedWords';

interface LessonNotesProps {
  lesson: TextLesson;
  savedWords: SavedWords;
  onClose: () => void;
}

/** The side column of Read. */
export const LessonNotes = ({ lesson, savedWords, onClose }: LessonNotesProps) => {
  const [open, setOpen] = useState<'glossary' | 'grammar'>('glossary');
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
              onClick={() => setOpen(value)}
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
          <Glossary items={lesson.glossary} savedWords={savedWords} />
        ) : (
          <GrammarNotes notes={lesson.grammar_notes} />
        )}
      </div>
    </>
  );
};
