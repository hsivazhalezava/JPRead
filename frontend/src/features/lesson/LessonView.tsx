import { useState } from 'react';
import { useSearchParams } from 'react-router';
import type { Lesson, TextLesson } from '../../api/types';
import { BookView } from './BookView';
import { LessonHeader } from './LessonHeader';
import { MissingAudio } from './MissingAudio';
import { Player } from './Player';
import { ReadStep } from './ReadStep';
import { TranslateStep } from './TranslateStep';
import { useTranslationWork } from './useTranslationWork';

const STEPS = ['listen', 'read', 'translate'] as const;
type Step = (typeof STEPS)[number];
const STEP_NAMES: Record<Step, string> = { listen: 'Listen', read: 'Read', translate: 'Translate' };

const isStep = (value: string | null): value is Step => {
  return STEPS.some((step) => step === value);
};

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
  const [params, setParams] = useSearchParams();
  const [current, setCurrent] = useState(0);
  const [furigana, setFurigana] = useState(true);
  const [work, setWork] = useTranslationWork(lesson.id);

  const fromUrl = params.get('step');
  const step: Step = isStep(fromUrl) ? fromUrl : 'listen';
  const next = STEPS[STEPS.indexOf(step) + 1];
  const goTo = (to: Step) => void setParams({ step: to }, { replace: true });
  const hasAudio = lesson.sentences.length > 0 && lesson.sentences.every((s) => s.audio_url);

  return (
    <article>
      <LessonHeader lesson={lesson} />
      <nav aria-label="Lesson steps">
        {STEPS.map((s, i) => (
          <button
            key={s}
            type="button"
            aria-current={s === step ? 'step' : undefined}
            disabled={s === step}
            onClick={() => goTo(s)}
          >
            {i + 1}. {STEP_NAMES[s]}
          </button>
        ))}
      </nav>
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
      {next && (
        <p>
          <button type="button" onClick={() => goTo(next)}>
            Next: {STEP_NAMES[next]}
          </button>
        </p>
      )}
      <footer>
        <p>{lesson.attribution}</p>
        {lesson.url && (
          <p>
            <a href={lesson.url}>Original article</a>
          </p>
        )}
        {lesson.dictionary_credit && <p>Dictionary: {lesson.dictionary_credit}</p>}
      </footer>
    </article>
  );
};
