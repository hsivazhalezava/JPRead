import { useState } from 'react';
import { Link, useNavigate } from 'react-router';
import { apiPaths } from '../../api/paths';
import { RUN_SOURCES, type LessonStatus, type LessonSummary } from '../../api/types';
import { Disclosure } from '../../components/Disclosure';
import { Field } from '../../components/Field';
import { LessonLabels } from '../../components/LessonLabels';
import { LoadState } from '../../components/LoadState';
import { Table } from '../../components/Table';
import { useGet } from '../../hooks/useGet';
import { bookLevel, count, formatDate, sourceLabel } from '../../utils/format';
import { AppRoute, lessonRoute } from '../../utils/routes';
import { PasteForm } from '../paste/PasteForm';
import styles from './LibraryPage.module.css';
import { UnfinishedLessons } from './UnfinishedLessons';

const LEVELS = ['N4', 'N3', 'N2', 'N1'];
const AUDIO_NOTES = {
  all: null,
  some: 'Audio incomplete',
  none: 'No audio',
};
const STATUS_NAMES: Record<LessonStatus, string> = {
  new: 'New',
  started: 'Started',
  done: 'Done',
};

export const LibraryPage = () => {
  const [source, setSource] = useState('');
  const [level, setLevel] = useState('');
  const navigate = useNavigate();
  const query = new URLSearchParams();
  if (source) query.set('source', source);
  if (level) query.set('level', level);
  const { data, error, reload } = useGet<LessonSummary[]>(
    `${apiPaths.lessons}?${query.toString()}`,
  );

  return (
    <>
      <h1>Library</h1>
      <Disclosure summary="Paste text">
        {/* Today shows the progress. */}
        <PasteForm onStarted={() => navigate(AppRoute.TODAY)} />
      </Disclosure>
      <div className={styles.filters}>
        <Field label="Source">
          {(control) => (
            <select {...control} value={source} onChange={(event) => setSource(event.target.value)}>
              <option value="">All</option>
              {RUN_SOURCES.map((s) => (
                <option key={s} value={s}>
                  {sourceLabel(s)}
                </option>
              ))}
            </select>
          )}
        </Field>
        <Field label="Level">
          {(control) => (
            <select {...control} value={level} onChange={(event) => setLevel(event.target.value)}>
              <option value="">All</option>
              {LEVELS.map((l) => (
                <option key={l}>{l}</option>
              ))}
            </select>
          )}
        </Field>
      </div>
      {data ? (
        <Lessons lessons={data} filtered={query.size > 0} />
      ) : (
        <LoadState error={error} onRetry={reload} />
      )}
      <UnfinishedLessons />
    </>
  );
};

interface LessonTableProps {
  lessons: LessonSummary[];
}

interface LessonsProps extends LessonTableProps {
  filtered: boolean;
}

const Lessons = ({ lessons, filtered }: LessonsProps) => {
  return (
    <>
      <p role="status">{count(lessons.length, 'lesson')}</p>
      {lessons.length > 0 ? <LessonTable lessons={lessons} /> : <NoLessons filtered={filtered} />}
    </>
  );
};

const NoLessons = ({ filtered }: Pick<LessonsProps, 'filtered'>) => {
  if (filtered) return <p>No lessons match these filters.</p>;
  return <p>No lessons yet. Make the first one on the Today screen.</p>;
};

const LessonTable = ({ lessons }: LessonTableProps) => {
  return (
    <Table>
      <thead>
        <tr>
          <th scope="col">Date</th>
          <th scope="col">Title</th>
          <th scope="col">Source</th>
          <th scope="col">Level</th>
          <th scope="col">Status</th>
          <th scope="col">Notes</th>
        </tr>
      </thead>
      <tbody>
        {lessons.map((lesson) => (
          <tr key={lesson.id}>
            <td>{formatDate(lesson.lesson_date)}</td>
            <td>
              <Link to={lessonRoute(lesson.id)} lang="ja">
                {lesson.title}
              </Link>
              {lesson.published_on && (
                <div>Originally published {formatDate(lesson.published_on)}</div>
              )}
            </td>
            <td>{sourceLabel(lesson.source)}</td>
            <td>
              <LessonLevel lesson={lesson} />
            </td>
            <td>{STATUS_NAMES[lesson.status]}</td>
            <td>
              <LessonLabels lesson={lesson} />
              {AUDIO_NOTES[lesson.audio]}
            </td>
          </tr>
        ))}
      </tbody>
    </Table>
  );
};

interface LessonLevelProps {
  lesson: Pick<LessonSummary, 'book_level' | 'estimated_level' | 'target_level'>;
}

const LessonLevel = ({ lesson }: LessonLevelProps) => {
  if (lesson.book_level !== null) return bookLevel(lesson.book_level);
  return (
    <>
      {lesson.estimated_level ? `about ${lesson.estimated_level}` : 'not estimated'}
      <div>target {lesson.target_level}</div>
    </>
  );
};
