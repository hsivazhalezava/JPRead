import { useState } from 'react';
import type { Lesson, LessonStep, TextLesson } from '../../api/types';
import { BookView } from './BookView';
import { FinishLesson } from './FinishLesson';
import { LessonFooter } from './LessonFooter';
import { LessonFrame } from './LessonFrame';
import { LessonHeader } from './LessonHeader';
import { MissingAudio } from './MissingAudio';
import { Player } from './Player';
import { RateLesson } from './RateLesson';
import { ReadStep } from './ReadStep';
import { StepPanel } from './StepPanel';
import { TranslateStep } from './TranslateStep';
import { useCoach } from './useCoach';
import { useLessonProgress } from './useLessonProgress';
import { useMakeAudio } from './useMakeAudio';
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
  const [notes, setNotes] = useState(true);
  const [work, setWork] = useTranslationWork(lesson.id, lesson.feedback);
  const coach = useCoach(lesson);
  const makeAudio = useMakeAudio(lesson.id, onLessonChange);

  const hasAudio = lesson.sentences.some((s) => s.audio_url);

  return (
    <LessonFrame
      steps={STEPS}
      progress={progress}
      header={<LessonHeader lesson={lesson} />}
      intro="Listen first. The text is hidden until the Read step."
      player={(layout) =>
        hasAudio ? (
          <Player
            layout={layout}
            text={lesson.text}
            sentences={lesson.sentences}
            current={current}
            onCurrentChange={setCurrent}
            credit={lesson.voice_credit}
            makeAudio={makeAudio}
          />
        ) : (
          <MissingAudio layout={layout} makeAudio={makeAudio} />
        )
      }
      footer={<LessonFooter lesson={lesson} linkText="Original article" />}
    >
      {(frame) =>
        progress.step === 'read' ? (
          <ReadStep
            frame={frame}
            lesson={lesson}
            current={hasAudio ? current : null}
            furigana={furigana}
            onFuriganaChange={setFurigana}
            notes={notes}
            onNotesChange={setNotes}
          />
        ) : (
          <StepPanel frame={frame}>
            <TranslateStep
              sentences={lesson.sentences}
              furigana={furigana}
              work={work}
              onWorkChange={setWork}
              coach={coach}
            />
            <FinishLesson lesson={lesson} progress={progress}>
              <RateLesson lesson={lesson} />
            </FinishLesson>
          </StepPanel>
        )
      }
    </LessonFrame>
  );
};
