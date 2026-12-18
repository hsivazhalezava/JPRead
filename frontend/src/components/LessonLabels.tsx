import type { LessonSummary } from '../api/types';

interface LessonLabelsProps {
  lesson: Pick<
    LessonSummary,
    'part' | 'parts_total' | 'harder_than_requested' | 'length_off_target' | 'generated_in_dev_mode'
  >;
}

export const LessonLabels = ({ lesson }: LessonLabelsProps) => {
  const labels = [
    lesson.parts_total > 1 && `Part ${lesson.part} of ${lesson.parts_total}`,
    lesson.harder_than_requested && 'Harder than requested',
    lesson.length_off_target && 'Length off target',
    lesson.generated_in_dev_mode && 'Dev: made with the cheaper model',
  ].filter((label) => label !== false);
  if (labels.length === 0) return null;
  return (
    <ul aria-label="Labels">
      {labels.map((label) => (
        <li key={label}>{label}</li>
      ))}
    </ul>
  );
};
