import { useId, useRef, useState } from 'react';
import type { GrammarNote, TextLesson } from '../../api/types';
import { Switch } from '../../components/Switch';
import { LessonNotes, type NotesTab } from './LessonNotes';
import styles from './ReadStep.module.css';
import { ReadText } from './ReadText';
import { StepPanel, type StepPanelFrame } from './StepPanel';
import { useKnownGrammar } from './useKnownGrammar';
import { useWordLists } from './useWordLists';
import { WordErrors } from './WordErrors';

/** Null if there is an original text to compare with. */
const whyNoOriginal = ({ text, source_text }: TextLesson): string | null => {
  if (!source_text.trim()) return "The original text isn't available for this lesson.";
  if (source_text.trim() === text.trim()) return 'This lesson uses the original text as it is.';
  return null;
};

interface ReadStepProps {
  frame: StepPanelFrame;
  lesson: TextLesson;
  /** Sentence of the player, from 0. Null without audio. */
  current: number | null;
  furigana: boolean;
  onFuriganaChange: (on: boolean) => void;
  /** Mark the phrases of the grammar notes. */
  showGrammar: boolean;
  onShowGrammarChange: (on: boolean) => void;
  /** The side column with the glossary and the grammar. */
  notes: boolean;
  onNotesChange: (on: boolean) => void;
}

export const ReadStep = ({
  frame,
  lesson,
  current,
  furigana,
  onFuriganaChange,
  showGrammar,
  onShowGrammarChange,
  notes,
  onNotesChange,
}: ReadStepProps) => {
  const [original, setOriginal] = useState(false);
  const [tab, setTab] = useState<NotesTab>('glossary');
  // Asked for in a word card. A new object each time, so that the same note can be opened again.
  const [noteRequest, setNoteRequest] = useState<{ note: GrammarNote } | null>(null);
  const wordLists = useWordLists(lesson.id);
  const knownNotes = useKnownGrammar(lesson.id);
  const notesSwitch = useRef<HTMLButtonElement>(null);
  const whyId = useId();
  const why = whyNoOriginal(lesson);
  const changeNotes = (on: boolean) => {
    setNoteRequest(null);
    onNotesChange(on);
  };
  const openNote = (note: GrammarNote) => {
    setNoteRequest({ note });
    setTab('grammar');
    onNotesChange(true);
  };

  return (
    <StepPanel
      frame={frame}
      toolbar={
        <>
          <Switch checked={furigana} onChange={onFuriganaChange}>
            Furigana
          </Switch>
          <Switch
            checked={original}
            onChange={setOriginal}
            disabled={why !== null}
            describedBy={why ? whyId : undefined}
          >
            Original text beside it
          </Switch>
          {why && (
            <span id={whyId} className={styles.why}>
              {why}
            </span>
          )}
          {lesson.grammar_notes.length > 0 && (
            <Switch checked={showGrammar} onChange={onShowGrammarChange}>
              Grammar
            </Switch>
          )}
          <Switch ref={notesSwitch} checked={notes} onChange={changeNotes}>
            Glossary and grammar
          </Switch>
          <span className={styles.hint}>
            Point at an underlined word to look it up. Click to keep it open.
          </span>
        </>
      }
      wide
      aside={
        notes && (
          <LessonNotes
            lesson={lesson}
            wordLists={wordLists}
            knownNotes={knownNotes}
            furigana={furigana}
            tab={tab}
            onTabChange={(next) => {
              setNoteRequest(null);
              setTab(next);
            }}
            noteRequest={noteRequest}
            onClose={() => {
              changeNotes(false);
              notesSwitch.current?.focus(); // the pressed button is gone
            }}
          />
        )
      }
      asideLabel="Glossary and grammar"
    >
      <ReadText
        lesson={lesson}
        current={current}
        furigana={furigana}
        original={original}
        showGrammar={showGrammar}
        onOpenNote={openNote}
        wordLists={wordLists}
      />
      <WordErrors wordLists={wordLists} />
    </StepPanel>
  );
};
