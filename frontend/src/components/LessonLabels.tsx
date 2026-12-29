import type { LessonSummary } from '../api/types';
import { Chip, type ChipTone } from './Chip';
import styles from './LessonLabels.module.css';

interface LessonLabelsProps {
  lesson: Pick<
    LessonSummary,
    | 'part'
    | 'parts_total'
    | 'is_remake'
    | 'harder_than_requested'
    | 'length_off_target'
    | 'generated_in_dev_mode'
  >;
  /** Not for the Library, where these lessons have a table of their own. */
  isOutdated?: boolean;
}

interface Label {
  text: string;
  tone: ChipTone;
  applies: boolean;
}

export const LessonLabels = ({ lesson, isOutdated = false }: LessonLabelsProps) => {
  const all: Label[] = [
    {
      text: `Part ${lesson.part} of ${lesson.parts_total}`,
      tone: 'neutral',
      applies: lesson.parts_total > 1,
    },
    { text: 'Outdated', tone: 'warn', applies: isOutdated },
    { text: 'Remake', tone: 'neutral', applies: lesson.is_remake },
    { text: 'Harder than requested', tone: 'warn', applies: lesson.harder_than_requested },
    { text: 'Length off target', tone: 'warn', applies: lesson.length_off_target },
    {
      text: 'Lite: made with the cheaper model',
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
