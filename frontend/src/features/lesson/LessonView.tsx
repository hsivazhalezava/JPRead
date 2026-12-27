import { useState } from 'react';
import { Source, type Lesson, type LessonStep, type TextLesson } from '../../api/types';
import { sourceLabel } from '../../utils/format';
import { BookView } from './BookView';
import { LessonFooter } from './LessonFooter';
import { LessonFrame } from './LessonFrame';
import { LessonHeader } from './LessonHeader';
import { MissingAudio } from './MissingAudio';
import { Player } from './Player';
import { ReadStep } from './ReadStep';
import { TranslateStep } from './TranslateStep';
import { useCoach } from './useCoach';
import { useLessonProgress } from './useLessonProgress';
import { useMakeAudio } from './useMakeAudio';
import { useRating } from './useRating';
import { useTranslationWork } from './useTranslationWork';

const STEPS: LessonStep[] = ['listen', 'read', 'translate'];

interface LessonViewProps {
  lesson: Lesson;
  onLessonChange: (lesson: Lesson) => void;
}

/** A lesson with its steps. Give it the lesson id as key, so that nothing carries over to another lesson. */
export const LessonView = ({ lesson, onLessonChange }: LessonViewProps) => {
  if (lesson.book) return <BookView lesson={lesson} />;
  return <TextLessonView lesson={lesson} onLessonChange={onLessonChange} />;
};

interface TextLessonViewProps extends LessonViewProps {
  lesson: TextLesson;
}

const TextLessonView = ({ lesson, onLessonChange }: TextLessonViewProps) => {
  const progress = useLessonProgress(lesson, STEPS);
  const [current, setCurrent] = useState(0);
  const [furigana, setFurigana] = useState(true);
  const [showGrammar, setShowGrammar] = useState(true);
  // Off in Translate: reading the kanji is part of the exercise there.
  const [translateFurigana, setTranslateFurigana] = useState(false);
  // The side columns are hidden at first, to save space.
  const [actions, setActions] = useState(false);
  const [notes, setNotes] = useState(false);
  const [work, setWork] = useTranslationWork(lesson.id, lesson.feedback);
  const coach = useCoach(lesson);
  const rating = useRating(lesson);
  const makeAudio = useMakeAudio(lesson.id, onLessonChange);

  const hasAudio = lesson.sentences.some((s) => s.audio_url);

  return (
    <LessonFrame
      steps={STEPS}
      progress={progress}
      title={lesson.title}
      publishedOn={lesson.published_on}
      header={<LessonHeader lesson={lesson} />}
      intro="Listen first. The text is hidden until the Read step."
      player={(layout, openStep) => {
        if (hasAudio)
          return (
            <Player
              layout={layout}
              text={lesson.text}
              sentences={lesson.sentences}
              current={current}
              onCurrentChange={setCurrent}
              credit={lesson.voice_credit}
              makeAudio={makeAudio}
            />
          );
        // Nothing in the other steps, also while it is being made.
        if (layout === 'bar') return null;
        return <MissingAudio makeAudio={makeAudio} onRead={() => openStep('read')} />;
      }}
      footer={
        <LessonFooter
          lesson={lesson}
          linkText={`Original ${lesson.source === Source.SCP_JP ? 'story' : 'article'} on ${sourceLabel(lesson.source)}`}
          voice={lesson.voice_credit}
        />
      }
    >
      {(frame) =>
        progress.step === 'read' ? (
          <ReadStep
            frame={frame}
            lesson={lesson}
            current={hasAudio ? current : null}
            furigana={furigana}
            onFuriganaChange={setFurigana}
            showGrammar={showGrammar}
            onShowGrammarChange={setShowGrammar}
            notes={notes}
            onNotesChange={setNotes}
          />
        ) : (
          <TranslateStep
            frame={frame}
            lesson={lesson}
            furigana={translateFurigana}
            onFuriganaChange={setTranslateFurigana}
            actions={actions}
            onActionsChange={setActions}
            work={work}
            onWorkChange={setWork}
            coach={coach}
            progress={progress}
            rating={rating}
          />
        )
      }
    </LessonFrame>
  );
};
