import type { LessonSummary } from '../api/types';
import { Chip, type ChipTone } from './Chip';
import styles from './LessonLabels.module.css';

interface LessonLabelsProps {
  lesson: Pick<
    LessonSummary,
    'part' | 'parts_total' | 'harder_than_requested' | 'length_off_target' | 'generated_in_dev_mode'
  >;
  /** For a list, where the long texts do not fit. */
  compact?: boolean;
}

interface Label {
  text: string;
  tone: ChipTone;
  applies: boolean;
}

export const LessonLabels = ({ lesson, compact = false }: LessonLabelsProps) => {
  const all: Label[] = [
    {
      text: `Part ${lesson.part} of ${lesson.parts_total}`,
      tone: 'neutral',
      applies: lesson.parts_total > 1,
    },
    { text: 'Harder than requested', tone: 'warn', applies: lesson.harder_than_requested },
    { text: 'Length off target', tone: 'warn', applies: lesson.length_off_target },
    {
      text: compact ? 'Lite' : 'Lite: made with the cheaper model',
      tone: 'dashed',
      applies: lesson.generated_in_dev_mode,
    },
  ];
  const labels = all.filter((label) => label.applies);
  if (labels.length === 0) return null;
  return (
    <ul aria-label="Labels" className={styles.labels}>
      {labels.map(({ text, tone }) => (
        <li key={text}>
          <Chip tone={tone}>{text}</Chip>
        </li>
      ))}
    </ul>
  );
};
