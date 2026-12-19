import { useState } from 'react';
import { put } from '../../api/client';
import { apiPaths } from '../../api/paths';
import type { Lesson, LessonStep, Progress, ProgressChange } from '../../api/types';
import { useAction } from '../../hooks/useAction';
import { useStep } from './useStep';

export interface LessonProgress {
  step: LessonStep;
  goTo: (step: LessonStep) => void;
  done: boolean;
  /** A new lesson counts as started when it is played. */
  onPlay: () => void;
  finish: () => void;
  busy: boolean;
  error: string | null;
}

/** The open step and how far the learner got, stored on the server. */
export const useLessonProgress = (
  lesson: Pick<Lesson, 'id' | 'progress'>,
  steps: readonly LessonStep[],
): LessonProgress => {
  const [step, setStep] = useStep(steps, lesson.progress.last_step);
  const [progress, setProgress] = useState(lesson.progress);
  const { busy, error, run } = useAction();
  const save = (change: ProgressChange) =>
    void run(async () =>
      setProgress(await put<Progress>(apiPaths.lessonProgress(lesson.id), change)),
    );

  return {
    step,
    goTo: (to) => {
      setStep(to);
      save({ step: to });
    },
    done: progress.status === 'done',
    onPlay: () => {
      if (progress.status === 'new') save({ step });
    },
    finish: () => save({ step, finished: true }),
    busy,
    error,
  };
};
