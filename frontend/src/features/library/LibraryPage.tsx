import { useState, type ReactNode } from 'react';
import { useNavigate } from 'react-router';
import { apiPaths } from '../../api/paths';
import type { LessonSummary } from '../../api/types';
import { Button } from '../../components/Button';
import { ButtonLink } from '../../components/ButtonLink';
import { Chip } from '../../components/Chip';
import { Disclosure } from '../../components/Disclosure';
import { EmptyState } from '../../components/EmptyState';
import { LoadState } from '../../components/LoadState';
import { PageHeader } from '../../components/PageHeader';
import { SidePanel } from '../../components/SidePanel';
import { useGet } from '../../hooks/useGet';
import { count } from '../../utils/format';
import { AppRoute } from '../../utils/routes';
import { PasteForm } from '../paste/PasteForm';
import { applyFilters, isFiltered, levelsOf, NO_FILTERS } from './filters';
import { LessonTable } from './LessonTable';
import { LibraryFilters } from './LibraryFilters';
import styles from './LibraryPage.module.css';
import { StoppedLessons } from './StoppedLessons';

const DONE_PAGE = 9;
const UNFINISHED_PAGE = 5;

export const LibraryPage = () => {
  const [pasting, setPasting] = useState(false);
  const navigate = useNavigate();
  const { data, error, reload } = useGet<LessonSummary[]>(apiPaths.lessons);
  const pasteButton = <Button onClick={() => setPasting(true)}>Paste text</Button>;

  return (
    <>
      <PageHeader title="Library" note={data && data.length > 0 && count(data.length, 'lesson')}>
        {pasteButton}
      </PageHeader>
      {!data && <LoadState error={error} onRetry={reload} />}
      {data?.length === 0 && <NoLessons>{pasteButton}</NoLessons>}
      {data && data.length > 0 && <Lessons lessons={data} />}
      <StoppedLessons />
      <SidePanel
        title="Paste your own text"
        note="It becomes a private lesson, kept in your Library only."
        open={pasting}
        onClose={() => setPasting(false)}
      >
        {/* Today shows the progress. */}
        <PasteForm onStarted={() => navigate(AppRoute.TODAY)} onCancel={() => setPasting(false)} />
      </SidePanel>
    </>
  );
};

interface NoLessonsProps {
  children: ReactNode;
}

const NoLessons = ({ children }: NoLessonsProps) => {
  const preview = (
    <div className={styles.preview}>
      <small>Title</small>
      <small>Level</small>
      <small>Status</small>
      <span lang="ja">今日のレッスン</span>
      <span>about N3</span>
      <span>
        <Chip>New</Chip>
      </span>
    </div>
  );
  return (
    <EmptyState title="No lessons yet" preview={preview}>
      <p>
        Every lesson you make is kept here, so you can finish it later or read it again. Make one on
        Today, or paste Japanese text of your own.
      </p>
      <div className={styles.actions}>
        <ButtonLink variant="primary" to={AppRoute.TODAY}>
          Go to Today
        </ButtonLink>
        {children}
      </div>
    </EmptyState>
  );
};

interface LessonsProps {
  lessons: LessonSummary[];
}

const Lessons = ({ lessons }: LessonsProps) => {
  const [filters, setFilters] = useState(NO_FILTERS);
  const found = applyFilters(lessons, filters);
  const done = found.filter((lesson) => lesson.status === 'done');
  const unfinished = found.filter((lesson) => lesson.status !== 'done');
  const key = JSON.stringify(filters);

  return (
    <>
      <LibraryFilters filters={filters} levels={levelsOf(lessons)} onChange={setFilters} />
      <p role="status" className={styles.result}>
        {isFiltered(filters) ? `Found ${count(found.length, 'lesson')}` : 'Newest first'}
      </p>
      {found.length === 0 && (
        <section className={styles.noMatch}>
          <div>
            <h2>No lessons match</h2>
            <p>Try fewer words, or other filters.</p>
            <Button onClick={() => setFilters(NO_FILTERS)}>Clear search and filters</Button>
          </div>
          <div className={styles.searchNote}>
            <strong>Search looks at titles only</strong>
            <p>Titles are the original Japanese ones, so search in Japanese: kanji or kana.</p>
          </div>
        </section>
      )}
      {done.length > 0 && (
        <section>
          <h2>
            Done <span className={styles.count}>{done.length}</span>
          </h2>
          <LessonTable
            key={key}
            lessons={done}
            pageSize={DONE_PAGE}
            pagerLabel="Pages of done lessons"
          />
        </section>
      )}
      {unfinished.length > 0 && (
        <Disclosure
          open
          className={styles.section}
          summary={
            <h2>
              Unfinished <span className={styles.count}>{unfinished.length}</span>
            </h2>
          }
        >
          <LessonTable
            key={key}
            lessons={unfinished}
            pageSize={UNFINISHED_PAGE}
            pagerLabel="Pages of unfinished lessons"
          />
        </Disclosure>
      )}
    </>
  );
};
