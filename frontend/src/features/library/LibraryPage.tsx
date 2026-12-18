import { useState } from 'react';
import { Link } from 'react-router';
import { RUN_SOURCES, type LessonSummary } from '../../api/types';
import { LessonLabels } from '../../components/LessonLabels';
import { LoadState } from '../../components/LoadState';
import { useGet } from '../../hooks/useGet';
import { bookLevel, count, formatDate, sourceLabel } from '../../utils/format';
import { UnfinishedLessons } from './UnfinishedLessons';

const LEVELS = ['N4', 'N3', 'N2', 'N1'];
const AUDIO_NOTES = { all: null, some: 'Audio incomplete', none: 'No audio' };

export const LibraryPage = () => {
  const [source, setSource] = useState('');
  const [level, setLevel] = useState('');
  const query = new URLSearchParams();
  if (source) query.set('source', source);
  if (level) query.set('level', level);
  const { data, error, reload } = useGet<LessonSummary[]>(`/lessons?${query.toString()}`);

  return (
    <>
      <h1>Library</h1>
      <label>
        Source{' '}
        <select value={source} onChange={(event) => setSource(event.target.value)}>
          <option value="">All</option>
          {RUN_SOURCES.map((s) => (
            <option key={s} value={s}>
              {sourceLabel(s)}
            </option>
          ))}
        </select>
      </label>{' '}
      <label>
        Level{' '}
        <select value={level} onChange={(event) => setLevel(event.target.value)}>
          <option value="">All</option>
          {LEVELS.map((l) => (
            <option key={l}>{l}</option>
          ))}
        </select>
      </label>
      {data ? (
        <>
          <p role="status">{count(data.length, 'lesson')}</p>
          {data.length > 0 ? (
            <LessonTable lessons={data} />
          ) : (
            <p>
              {source || level
                ? 'No lessons match these filters.'
                : 'No lessons yet. Make the first one on the Today screen.'}
            </p>
          )}
        </>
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

const LessonTable = ({ lessons }: LessonTableProps) => {
  return (
    <table>
      <thead>
        <tr>
          <th scope="col">Date</th>
          <th scope="col">Title</th>
          <th scope="col">Source</th>
          <th scope="col">Level</th>
          <th scope="col">Notes</th>
        </tr>
      </thead>
      <tbody>
        {lessons.map((lesson) => (
          <tr key={lesson.id}>
            <td>{formatDate(lesson.lesson_date)}</td>
            <td>
              <Link to={`/lessons/${lesson.id}`} lang="ja">
                {lesson.title}
              </Link>
              {lesson.published_on && (
                <div>Originally published {formatDate(lesson.published_on)}</div>
              )}
            </td>
            <td>{sourceLabel(lesson.source)}</td>
            <td>
              {lesson.book_level !== null ? (
                bookLevel(lesson.book_level)
              ) : (
                <>
                  {lesson.estimated_level ? `about ${lesson.estimated_level}` : 'not estimated'}
                  <div>target {lesson.target_level}</div>
                </>
              )}
            </td>
            <td>
              <LessonLabels lesson={lesson} />
              {AUDIO_NOTES[lesson.audio]}
            </td>
          </tr>
        ))}
      </tbody>
    </table>
  );
};
