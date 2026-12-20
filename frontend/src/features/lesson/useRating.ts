import { useState } from 'react';
import { post } from '../../api/client';
import { apiPaths } from '../../api/paths';
import type { Lesson, Rating } from '../../api/types';
import { useAction } from '../../hooks/useAction';

export interface LessonRating {
  value: Rating | null;
  rate: (value: Rating) => void;
  busy: boolean;
  error: string | null;
}

/** The learner's rating. Use it above the steps, so that it is not lost between them. */
export const useRating = (lesson: Pick<Lesson, 'id' | 'rating'>): LessonRating => {
  const [value, setValue] = useState(lesson.rating);
  const { busy, error, run } = useAction();
  return {
    value,
    rate: (rating) =>
      void run(async () => {
        const stored = await post<{ rating: Rating }>(apiPaths.lessonRating(lesson.id), { rating });
        setValue(stored.rating);
      }),
    busy,
    error,
  };
};
