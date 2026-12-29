import { useState } from 'react';
import type { Lesson, LessonStep, TextLesson } from '../../api/types';
import { originalLabel } from '../../utils/format';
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
  /** Shows the progress of a remake of this lesson. Gets the id of the new run. */
  onRemakeStarted: (runId: string) => Promise<void>;
}

/** Pass the lesson id as `key`, so that no state carries over to another lesson. */
export const LessonView = ({ lesson, ...actions }: LessonViewProps) => {
  if (lesson.book) return <BookView lesson={lesson} />;
  return <TextLessonView lesson={lesson} {...actions} />;
};

interface TextLessonViewProps extends LessonViewProps {
  lesson: TextLesson;
}

const TextLessonView = ({ lesson, onLessonChange, onRemakeStarted }: TextLessonViewProps) => {
  const progress = useLessonProgress(lesson, STEPS);
  const [current, setCurrent] = useState(0);
  const [furigana, setFurigana] = useState(true);
  const [highlightGrammar, setHighlightGrammar] = useState(true);
  // Off at first, because reading the kanji is part of the translation exercise.
  const [translateFurigana, setTranslateFurigana] = useState(false);
  // The side columns are hidden at first, to save space.
  const [isTranslationsPanelOpen, setIsTranslationsPanelOpen] = useState(false);
  const [isGlossaryOpen, setIsGlossaryOpen] = useState(false);
  const [work, setWork] = useTranslationWork(lesson.id, lesson.feedback);
  const coach = useCoach(lesson);
  const rating = useRating(lesson);
  const makeAudio = useMakeAudio(lesson.id, onLessonChange);

  const hasAudio = lesson.sentences.some((s) => s.audio_url);

  return (
    <LessonFrame
      steps={STEPS}
      progress={progress}
      originalTitle={lesson.title}
      publishedOn={lesson.published_on}
      header={<LessonHeader lesson={lesson} onRemakeStarted={onRemakeStarted} />}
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
        // A lesson without audio has no player bar in Read and Translate.
        if (layout === 'bar') return null;
        return <MissingAudio makeAudio={makeAudio} onRead={() => openStep('read')} />;
      }}
      footer={
        <LessonFooter
          lesson={lesson}
          linkText={originalLabel(lesson.source)}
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
            highlightGrammar={highlightGrammar}
            onHighlightGrammarChange={setHighlightGrammar}
            isGlossaryOpen={isGlossaryOpen}
            onGlossaryOpenChange={setIsGlossaryOpen}
          />
        ) : (
          <TranslateStep
            frame={frame}
            lesson={lesson}
            furigana={translateFurigana}
            onFuriganaChange={setTranslateFurigana}
            isTranslationsPanelOpen={isTranslationsPanelOpen}
            onTranslationsPanelOpenChange={setIsTranslationsPanelOpen}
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
