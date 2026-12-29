import type { ReactNode } from 'react';
import { Link } from 'react-router';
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

/** The column after the title. */
interface LessonColumn {
  columnName: string;
  className?: string;
  cell: (lesson: LessonSummary) => ReactNode;
}

const PUBLISHED: LessonColumn = {
  columnName: 'Originally published',
  className: styles.publishedColumn,
  cell: ({ published_on: published }) => (
    <span className={styles.date}>{published ? formatShortDate(published) : '-'}</span>
  ),
};

/** For outdated lessons. The newer ones are looked up in `lessons`. */
export const replacedBy = (lessons: LessonSummary[]): LessonColumn => ({
  columnName: 'Replaced by',
  className: styles.sourceColumn,
  cell: ({ newer_id: id }) => {
    const newer = lessons.find((lesson) => lesson.id === id);
    if (!newer) return '-';
    return (
      <Link to={lessonRoute(newer.id)}>The remake of {formatShortDate(newer.lesson_date)}</Link>
    );
  },
});

const columnsWith = (column: LessonColumn) => [
  { columnName: 'Date', className: styles.narrowColumn },
  { columnName: 'Title' },
  column,
  { columnName: 'Source', className: styles.sourceColumn },
  { columnName: 'Level', className: styles.levelColumn },
  { columnName: 'Status', className: styles.narrowColumn },
  { ariaColumnName: 'Delete', className: styles.deleteColumn },
];

interface LessonTableProps {
  lessons: LessonSummary[];
  pageSize: number;
  pagerLabel: string;
  column?: LessonColumn;
  onDelete: (lesson: LessonSummary) => void;
}

/** Pass the filters as `key`, to go back to page 1 when they change. */
export const LessonTable = ({
  lessons,
  pageSize,
  pagerLabel,
  column = PUBLISHED,
  onDelete,
}: LessonTableProps) => {
  return (
    <PagedTable
      columns={columnsWith(column)}
      items={lessons}
      pageSize={pageSize}
      pagerLabel={pagerLabel}
      noun="lessons"
      compact
    >
      {(lesson) => (
        <LessonRow key={lesson.id} lesson={lesson} column={column} onDelete={onDelete} />
      )}
    </PagedTable>
  );
};

interface LessonRowProps {
  lesson: LessonSummary;
  column: LessonColumn;
  onDelete: (lesson: LessonSummary) => void;
}

const LessonRow = ({ lesson, column, onDelete }: LessonRowProps) => {
  const part = lesson.parts_total > 1 ? `, part ${lesson.part}` : '';
  const audioNote = AUDIO_NOTES[lesson.audio];
  return (
    <tr>
      <td className={styles.date}>{formatShortDate(lesson.lesson_date)}</td>
      <TitleCell title={lesson.title} to={lessonRoute(lesson.id)}>
        {audioNote && <Chip tone="warn">{audioNote}</Chip>}
        <LessonLabels lesson={lesson} />
      </TitleCell>
      <td>{column.cell(lesson)}</td>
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
