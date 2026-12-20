import { useState } from 'react';
import { Link } from 'react-router';
import type { LessonStatus, LessonSummary } from '../../api/types';
import { Chip, type ChipTone } from '../../components/Chip';
import { LessonLabels } from '../../components/LessonLabels';
import { Pager } from '../../components/Pager';
import { pageOf } from '../../components/pages';
import { Table } from '../../components/Table';
import { formatShortDate, sourceLabel } from '../../utils/format';
import { lessonRoute } from '../../utils/routes';
import { levelOf, STATUS_NAMES } from './filters';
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

interface LessonTableProps {
  lessons: LessonSummary[];
  pageSize: number;
  pagerLabel: string;
}

/** Give it the filters as key, so that other lessons start at the first page. */
export const LessonTable = ({ lessons, pageSize, pagerLabel }: LessonTableProps) => {
  const [wanted, setPage] = useState(0);
  const { rows, page } = pageOf(lessons, wanted, pageSize);
  return (
    <>
      <Table fixed>
        <thead>
          <tr>
            <th scope="col" className={styles.narrowColumn}>
              Date
            </th>
            <th scope="col">Title</th>
            <th scope="col" className={styles.publishedColumn}>
              Originally published
            </th>
            <th scope="col" className={styles.sourceColumn}>
              Source
            </th>
            <th scope="col" className={styles.levelColumn}>
              Level
            </th>
            <th scope="col" className={styles.narrowColumn}>
              Status
            </th>
          </tr>
        </thead>
        <tbody>
          {rows.map((lesson) => (
            <LessonRow key={lesson.id} lesson={lesson} />
          ))}
        </tbody>
      </Table>
      <Pager
        label={pagerLabel}
        noun="lessons"
        total={lessons.length}
        size={pageSize}
        page={page}
        onPageChange={setPage}
      />
    </>
  );
};

interface LessonRowProps {
  lesson: LessonSummary;
}

const LessonRow = ({ lesson }: LessonRowProps) => {
  const audioNote = AUDIO_NOTES[lesson.audio];
  return (
    <tr>
      <td className={styles.date}>{formatShortDate(lesson.lesson_date)}</td>
      <td>
        <div className={styles.title}>
          <Link to={lessonRoute(lesson.id)} lang="ja">
            {lesson.title}
          </Link>
          <LessonLabels lesson={lesson} compact />
          {audioNote && <Chip>{audioNote}</Chip>}
        </div>
      </td>
      <td className={styles.date}>
        {lesson.published_on ? formatShortDate(lesson.published_on) : '-'}
      </td>
      <td>{sourceLabel(lesson.source)}</td>
      <td>{levelOf(lesson)}</td>
      <td>
        <Chip tone={STATUS_TONES[lesson.status]}>{STATUS_NAMES[lesson.status]}</Chip>
      </td>
    </tr>
  );
};
