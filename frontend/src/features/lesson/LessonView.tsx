import { useState } from 'react';
import type { Lesson, TextLesson } from '../../api/types';
import { BookView } from './BookView';
import { LessonFooter } from './LessonFooter';
import { LessonHeader } from './LessonHeader';
import { MissingAudio } from './MissingAudio';
import { Player } from './Player';
import { ReadStep } from './ReadStep';
import { NextStep, STEP_NAMES, StepNav } from './StepNav';
import { TranslateStep } from './TranslateStep';
import { useStep, type Step } from './useStep';
import { useTranslationWork } from './useTranslationWork';

const STEPS: Step[] = ['listen', 'read', 'translate'];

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
  const [step, goTo] = useStep(STEPS);
  const [current, setCurrent] = useState(0);
  const [furigana, setFurigana] = useState(true);
  const [work, setWork] = useTranslationWork(lesson.id);

  const hasAudio = lesson.sentences.length > 0 && lesson.sentences.every((s) => s.audio_url);

  return (
    <article>
      <LessonHeader lesson={lesson} />
      <StepNav steps={STEPS} step={step} onStepChange={goTo} />
      {hasAudio ? (
        <Player
          sentences={lesson.sentences}
          current={current}
          onCurrentChange={setCurrent}
          credit={lesson.voice_credit}
        />
      ) : (
        <MissingAudio
          lessonId={lesson.id}
          partial={lesson.sentences.some((s) => s.audio_url)}
          onLessonChange={onLessonChange}
        />
      )}
      <section aria-label={STEP_NAMES[step]}>
        {step === 'listen' && <p>Listen first. The text is hidden until the Read step.</p>}
        {step === 'read' && (
          <ReadStep
            lesson={lesson}
            current={hasAudio ? current : null}
            furigana={furigana}
            onFuriganaChange={setFurigana}
          />
        )}
        {step === 'translate' && (
          <TranslateStep
            sentences={lesson.sentences}
            furigana={furigana}
            work={work}
            onWorkChange={setWork}
          />
        )}
      </section>
      <NextStep steps={STEPS} step={step} onStepChange={goTo} />
      <LessonFooter lesson={lesson} linkText="Original article" />
    </article>
  );
};
