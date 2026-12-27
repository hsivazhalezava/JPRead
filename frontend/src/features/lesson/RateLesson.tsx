import type { Rating } from '../../api/types';
import { ErrorText } from '../../components/ErrorText';
import { RadioGroup } from '../../components/RadioGroup';
import type { LessonRating } from './useRating';

const RATINGS: { value: Rating; label: string }[] = [
  { value: 'too_easy', label: 'Too easy' },
  { value: 'right', label: 'Right' },
  { value: 'too_hard', label: 'Too hard' },
];

interface RateLessonProps {
  rating: LessonRating;
}

export const RateLesson = ({ rating }: RateLessonProps) => {
  const { value, rate, busy, error } = rating;
  return (
    <RadioGroup
      legend="How hard was it?"
      optional
      heading
      fill
      options={RATINGS}
      value={value}
      disabled={busy}
      hint="This is development data for checking lessons. It changes neither later lessons nor your level."
      onChange={rate}
    >
      {value && !busy && !error && <p role="status">Saved. You can change it, but not clear it.</p>}
      <ErrorText error={error} />
    </RadioGroup>
  );
};
