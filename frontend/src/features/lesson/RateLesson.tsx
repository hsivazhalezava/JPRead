import { useState } from 'react';
import { post } from '../../api/client';
import { apiPaths } from '../../api/paths';
import type { Lesson, Rating } from '../../api/types';
import { ErrorText } from '../../components/ErrorText';
import { RadioGroup } from '../../components/RadioGroup';
import { useAction } from '../../hooks/useAction';

const RATINGS: { value: Rating; label: string }[] = [
  { value: 'too_easy', label: 'Too easy' },
  { value: 'right', label: 'Right' },
  { value: 'too_hard', label: 'Too hard' },
];

interface RateLessonProps {
  lesson: Pick<Lesson, 'id' | 'rating'>;
}

export const RateLesson = ({ lesson }: RateLessonProps) => {
  const [rating, setRating] = useState(lesson.rating);
  const { busy, error, run } = useAction();
  const rate = (value: Rating) =>
    void run(async () => {
      const stored = await post<{ rating: Rating }>(apiPaths.lessonRating(lesson.id), {
        rating: value,
      });
      setRating(stored.rating);
    });

  return (
    <RadioGroup
      legend="How hard was it? (optional)"
      options={RATINGS}
      value={rating}
      disabled={busy}
      onChange={rate}
    >
      <p>
        This is development data for checking lesson quality. It does not change future lessons or
        your level.
      </p>
      <ErrorText error={error} />
    </RadioGroup>
  );
};
