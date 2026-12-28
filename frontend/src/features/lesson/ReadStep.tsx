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

/** Why the original text cannot be shown. Null if it can. */
const whyNoOriginal = ({ text, source_text }: TextLesson): string | null => {
  if (!source_text.trim()) return "The original text isn't available for this lesson.";
  if (source_text.trim() === text.trim()) return 'This lesson uses the original text as it is.';
  return null;
};

interface ReadStepProps {
  frame: StepPanelFrame;
  lesson: TextLesson;
  /** Index of the sentence in the player. Null if the lesson has no audio. */
  current: number | null;
  furigana: boolean;
  onFuriganaChange: (on: boolean) => void;
  highlightGrammar: boolean;
  onHighlightGrammarChange: (on: boolean) => void;
  isGlossaryOpen: boolean;
  onGlossaryOpenChange: (on: boolean) => void;
}

export const ReadStep = ({
  frame,
  lesson,
  current,
  furigana,
  onFuriganaChange,
  highlightGrammar,
  onHighlightGrammarChange,
  isGlossaryOpen,
  onGlossaryOpenChange,
}: ReadStepProps) => {
  const [showOriginal, setShowOriginal] = useState(false);
  const [tab, setTab] = useState<NotesTab>('glossary');
  // Grammar note picked in a word card. An object, so that picking the same note again reopens it.
  const [noteRequest, setNoteRequest] = useState<{ note: GrammarNote } | null>(null);
  const wordLists = useWordLists(lesson.id);
  const knownNotes = useKnownGrammar(lesson.id);
  const glossarySwitch = useRef<HTMLButtonElement>(null);
  const whyId = useId();
  const why = whyNoOriginal(lesson);
  const changeGlossaryOpen = (on: boolean) => {
    setNoteRequest(null);
    onGlossaryOpenChange(on);
  };
  const openNote = (note: GrammarNote) => {
    setNoteRequest({ note });
    setTab('grammar');
    onGlossaryOpenChange(true);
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
            checked={showOriginal}
            onChange={setShowOriginal}
            disabled={why !== null}
            describedBy={why ? whyId : undefined}
          >
            Original text beside it
          </Switch>
          {lesson.grammar_notes.length > 0 && (
            <Switch checked={highlightGrammar} onChange={onHighlightGrammarChange}>
              Highlight grammar
            </Switch>
          )}
          <Switch ref={glossarySwitch} checked={isGlossaryOpen} onChange={changeGlossaryOpen}>
            Glossary and grammar
          </Switch>
          {why && (
            <span id={whyId} className={styles.why}>
              {why}
            </span>
          )}
        </>
      }
      aside={
        isGlossaryOpen && (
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
              changeGlossaryOpen(false);
              glossarySwitch.current?.focus(); // the close button unmounts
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
        showOriginal={showOriginal}
        highlightGrammar={highlightGrammar}
        onOpenNote={openNote}
        wordLists={wordLists}
      />
      <WordErrors wordLists={wordLists} />
    </StepPanel>
  );
};
