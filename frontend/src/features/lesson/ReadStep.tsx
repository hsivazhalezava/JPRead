import { useId, useRef, useState } from 'react';
import type { TextLesson } from '../../api/types';
import { Chip } from '../../components/Chip';
import { Switch } from '../../components/Switch';
import { LessonNotes } from './LessonNotes';
import styles from './ReadStep.module.css';
import { ReadText } from './ReadText';
import { StepPanel, type StepPanelFrame } from './StepPanel';
import { useSavedWords } from './useSavedWords';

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
  notes,
  onNotesChange,
}: ReadStepProps) => {
  const [original, setOriginal] = useState(false);
  const savedWords = useSavedWords(lesson.id);
  const notesSwitch = useRef<HTMLButtonElement>(null);
  const whyId = useId();
  const why = whyNoOriginal(lesson);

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
          <Switch ref={notesSwitch} checked={notes} onChange={onNotesChange}>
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
            savedWords={savedWords}
            onClose={() => {
              onNotesChange(false);
              notesSwitch.current?.focus(); // the pressed button is gone
            }}
          />
        )
      }
      asideLabel="Glossary and grammar"
    >
      {lesson.sentences.some((s) => s.check_reading) && (
        <p className={styles.note}>
          <Chip tone="warn">Check reading</Chip> The voice may read a word in that sentence
          differently from the furigana.
        </p>
      )}
      <ReadText
        lesson={lesson}
        current={current}
        furigana={furigana}
        original={original}
        savedWords={savedWords}
      />
    </StepPanel>
  );
};
