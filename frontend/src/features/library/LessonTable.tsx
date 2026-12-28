import type { LessonStatus, LessonSummary } from '../../api/types';
import { Chip, type ChipTone } from '../../components/Chip';
import { CloseIcon } from '../../components/CloseIcon';
import { IconButton } from '../../components/IconButton';
import { LessonLabels } from '../../components/LessonLabels';
import { PagedTable } from '../../components/PagedTable';
import { formatShortDate, sourceLabel } from '../../utils/format';
import { lessonRoute } from '../../utils/routes';
import { levelOf, STATUS_NAMES } from './filters';
import { LevelCell, TitleCell } from './LibraryCells';
import styles from './LibraryPage.module.css';

const AUDIO_NOTES = {
  all: null,
  some: 'Audio incomplete',
  none: 'No audio',
};
const STATUS_TONES: Record<LessonStatus, ChipTone> = {
  new: 'neutral',
  started: 'accent',
  done: 'ok',
};
const COLUMNS = [
  { columnName: 'Date', className: styles.narrowColumn },
  { columnName: 'Title' },
  { columnName: 'Originally published', className: styles.publishedColumn },
  { columnName: 'Source', className: styles.sourceColumn },
  { columnName: 'Level', className: styles.levelColumn },
  { columnName: 'Status', className: styles.narrowColumn },
  { ariaColumnName: 'Delete', className: styles.deleteColumn },
];

interface LessonTableProps {
  lessons: LessonSummary[];
  pageSize: number;
  pagerLabel: string;
  onDelete: (lesson: LessonSummary) => void;
}

/** Pass the filters as `key`, to go back to page 1 when they change. */
export const LessonTable = ({ lessons, pageSize, pagerLabel, onDelete }: LessonTableProps) => {
  return (
    <PagedTable
      columns={COLUMNS}
      items={lessons}
      pageSize={pageSize}
      pagerLabel={pagerLabel}
      noun="lessons"
      compact
    >
      {(lesson) => <LessonRow key={lesson.id} lesson={lesson} onDelete={onDelete} />}
    </PagedTable>
  );
};

interface LessonRowProps {
  lesson: LessonSummary;
  onDelete: (lesson: LessonSummary) => void;
}

const LessonRow = ({ lesson, onDelete }: LessonRowProps) => {
  const part = lesson.parts_total > 1 ? `, part ${lesson.part}` : '';
  const audioNote = AUDIO_NOTES[lesson.audio];
  return (
    <tr>
      <td className={styles.date}>{formatShortDate(lesson.lesson_date)}</td>
      <TitleCell title={lesson.title} to={lessonRoute(lesson.id)}>
        {audioNote && <Chip tone="warn">{audioNote}</Chip>}
        <LessonLabels lesson={lesson} />
      </TitleCell>
      <td className={styles.date}>
        {lesson.published_on ? formatShortDate(lesson.published_on) : '-'}
      </td>
      <td>{sourceLabel(lesson.source)}</td>
      <LevelCell level={levelOf(lesson)} />
      <td>
        <Chip outlined tone={STATUS_TONES[lesson.status]}>
          {STATUS_NAMES[lesson.status]}
        </Chip>
      </td>
      <td>
        <IconButton
          label={`Delete ${lesson.title}${part}`}
          variant="danger"
          size="small"
          onClick={() => onDelete(lesson)}
        >
          <CloseIcon />
        </IconButton>
      </td>
    </tr>
  );
};
