import { useState } from 'react';
import { post } from '../../api/client';
import { apiPaths } from '../../api/paths';
import type { Lesson, Rating } from '../../api/types';
import { ErrorText } from '../../components/ErrorText';
import { useAction } from '../../hooks/useAction';

const RATINGS: [Rating, string][] = [
  ['too_easy', 'Too easy'],
  ['right', 'Right'],
  ['too_hard', 'Too hard'],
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
    <fieldset disabled={busy}>
      <legend>How hard was it? (optional)</legend>
      {RATINGS.map(([value, name]) => (
        <label key={value}>
          <input
            type="radio"
            name="rating"
            checked={rating === value}
            onChange={() => rate(value)}
          />{' '}
          {name}{' '}
        </label>
      ))}
      <p>
        This is development data for checking lesson quality. It does not change future lessons or
        your level.
      </p>
      <ErrorText error={error} />
    </fieldset>
  );
};
