import { useRef } from 'react';
import type { SentenceFeedback, TextLesson } from '../../api/types';
import { Button } from '../../components/Button';
import { Switch } from '../../components/Switch';
import { FinishLesson } from './FinishLesson';
import { RateLesson } from './RateLesson';
import { StepPanel, type StepPanelFrame } from './StepPanel';
import { TranslateActions } from './TranslateActions';
import { TranslateSentence } from './TranslateSentence';
import styles from './TranslateStep.module.css';
import type { Coach } from './useCoach';
import type { LessonProgress } from './useLessonProgress';
import type { LessonRating } from './useRating';
import type { TranslationWork } from './useTranslationWork';

interface TranslateStepProps {
  frame: StepPanelFrame;
  lesson: TextLesson;
  furigana: boolean;
  onFuriganaChange: (on: boolean) => void;
  /** The side column with feedback, references and finish. */
  actions: boolean;
  onActionsChange: (on: boolean) => void;
  work: TranslationWork;
  onWorkChange: (work: TranslationWork) => void;
  coach: Coach;
  progress: LessonProgress;
  rating: LessonRating;
}

export const TranslateStep = ({
  frame,
  lesson,
  furigana,
  onFuriganaChange,
  actions,
  onActionsChange,
  work,
  onWorkChange,
  coach,
  progress,
  rating,
}: TranslateStepProps) => {
  const actionsSwitch = useRef<HTMLButtonElement>(null);
  const { sentences } = lesson;
  const { answers, revealed } = work;
  const answerTo = (index: number) => answers[index] ?? '';
  const feedback = new Map<number, SentenceFeedback | undefined>(
    sentences.map(({ index }) => [index, coach.feedbackOn(index, answerTo(index))]),
  );
  const translated = sentences.map((s) => s.index).filter((index) => answerTo(index).trim());
  const toSend = translated.filter((index) => !feedback.get(index));
  const reveal = (indexes: number[]) => onWorkChange({ ...work, revealed: indexes });

  return (
    <StepPanel
      frame={frame}
      toolbar={
        <>
          <Switch checked={furigana} onChange={onFuriganaChange}>
            Furigana
          </Switch>
          <Switch ref={actionsSwitch} checked={actions} onChange={onActionsChange}>
            Your translations
          </Switch>
          <span className={styles.hint}>
            Write your own English. Translate as many sentences as you like. None are required.
          </span>
        </>
      }
      wide
      aside={
        actions && (
          <TranslateActions
            onClose={() => {
              onActionsChange(false);
              actionsSwitch.current?.focus(); // the pressed button is gone
            }}
            total={sentences.length}
            translated={translated.length}
            waiting={toSend.length}
            coach={coach}
            onAsk={() => coach.ask(toSend, answers)}
            revealed={sentences.filter((s) => revealed.includes(s.index)).length}
            onRevealAll={() => reveal(sentences.map((s) => s.index))}
            onHideAll={() => reveal([])}
          >
            <FinishLesson
              lesson={lesson}
              progress={progress}
              summary={
                translated.length > 0
                  ? `You translated ${translated.length} of ${sentences.length} sentences.`
                  : undefined
              }
            >
              <RateLesson rating={rating} />
            </FinishLesson>
            {progress.done && (
              <Button variant="link" className={styles.back} onClick={() => frame.openStep('read')}>
                Back to the text
              </Button>
            )}
          </TranslateActions>
        )
      }
      asideLabel="Translation actions"
    >
      <ol className={styles.list}>
        {sentences.map((sentence) => {
          const { index } = sentence;
          return (
            <TranslateSentence
              key={index}
              sentence={sentence}
              furigana={furigana}
              answer={answerTo(index)}
              onAnswerChange={(answer) =>
                onWorkChange({ ...work, answers: { ...answers, [index]: answer } })
              }
              revealed={revealed.includes(index)}
              onRevealedChange={(on) =>
                reveal(on ? [...revealed, index] : revealed.filter((i) => i !== index))
              }
              feedback={feedback.get(index)}
            />
          );
        })}
      </ol>
    </StepPanel>
  );
};
