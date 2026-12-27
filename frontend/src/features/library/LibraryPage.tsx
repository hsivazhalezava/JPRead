import { useState, type ReactNode } from 'react';
import { useNavigate } from 'react-router';
import { apiPaths } from '../../api/paths';
import type { LessonSummary, UnfinishedLesson } from '../../api/types';
import { Button } from '../../components/Button';
import { ButtonLink } from '../../components/ButtonLink';
import { EmptyState } from '../../components/EmptyState';
import { ErrorText } from '../../components/ErrorText';
import { LoadState } from '../../components/LoadState';
import { PageHeader } from '../../components/PageHeader';
import { SidePanel } from '../../components/SidePanel';
import { useGet } from '../../hooks/useGet';
import { count } from '../../utils/format';
import { AppRoute } from '../../utils/routes';
import { PasteForm } from '../paste/PasteForm';
import { applyFilters, applyToStopped, isFiltered, levelsOf, NO_FILTERS } from './filters';
import { LessonTable } from './LessonTable';
import { LibraryFilters } from './LibraryFilters';
import styles from './LibraryPage.module.css';
import { LibrarySection } from './LibrarySection';
import { StoppedLessons } from './StoppedLessons';

const DONE_PAGE = 9;
const UNFINISHED_PAGE = 5;

export const LibraryPage = () => {
  const [pasting, setPasting] = useState(false);
  const navigate = useNavigate();
  const lessons = useGet<LessonSummary[]>(apiPaths.lessons);
  const stopped = useGet<UnfinishedLesson[]>(apiPaths.unfinishedRuns);
  const data = stopped.loading ? null : lessons.data; // both at once, so that nothing jumps
  const total = data ? data.length + (stopped.data?.length ?? 0) : 0;
  const pasteButton = <Button onClick={() => setPasting(true)}>Paste text</Button>;

  return (
    <>
      <PageHeader title="Library" note={total > 0 && count(total, 'lesson')}>
        {pasteButton}
      </PageHeader>
      {!data && <LoadState error={lessons.error} onRetry={lessons.reload} />}
      {data && stopped.error && <ErrorText error={`Lessons that stopped: ${stopped.error}`} />}
      {data && total === 0 && <NoLessons>{pasteButton}</NoLessons>}
      {data && total > 0 && <Lessons lessons={data} stopped={stopped.data ?? []} />}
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
    <>
      <div className={styles.previewHead}>
        <span>Date</span>
        <span>Title</span>
        <span>Level</span>
        <span>Status</span>
      </div>
      <div className={styles.previewRow} />
      <div className={styles.previewRow} />
      <div className={styles.previewRow} />
    </>
  );
  return (
    <EmptyState title="No lessons yet" preview={preview}>
      <p className={styles.lead}>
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
  stopped: UnfinishedLesson[];
}

const Lessons = ({ lessons, stopped }: LessonsProps) => {
  const [filters, setFilters] = useState(NO_FILTERS);
  const found = applyFilters(lessons, filters);
  const foundStopped = applyToStopped(stopped, filters);
  const done = found.filter((lesson) => lesson.status === 'done');
  const unfinished = found.filter((lesson) => lesson.status !== 'done');
  const shown = found.length + foundStopped.length;
  const total = lessons.length + stopped.length;
  const key = JSON.stringify(filters);

  return (
    <>
      <LibraryFilters filters={filters} levels={levelsOf(lessons, stopped)} onChange={setFilters} />
      <p role="status" className={styles.result}>
        {isFiltered(filters) ? `${shown} of ${count(total, 'lesson')}` : 'Newest first'}
      </p>
      {shown === 0 && <NoMatch query={filters.query} onClear={() => setFilters(NO_FILTERS)} />}
      {done.length > 0 && (
        <LibrarySection title="Done" total={done.length}>
          <LessonTable
            key={key}
            lessons={done}
            pageSize={DONE_PAGE}
            pagerLabel="Pages of done lessons"
          />
        </LibrarySection>
      )}
      {unfinished.length > 0 && (
        <LibrarySection title="Unfinished" total={unfinished.length}>
          <LessonTable
            key={key}
            lessons={unfinished}
            pageSize={UNFINISHED_PAGE}
            pagerLabel="Pages of unfinished lessons"
          />
        </LibrarySection>
      )}
      {foundStopped.length > 0 && (
        <LibrarySection
          title="Stopped while being made"
          total={foundStopped.length}
          note="Resume and Try again go on from the last finished step. The lesson becomes today's lesson. Failed ones are listed for two days."
        >
          <StoppedLessons key={key} lessons={foundStopped} />
        </LibrarySection>
      )}
    </>
  );
};

interface NoMatchProps {
  query: string;
  onClear: () => void;
}

const NoMatch = ({ query, onClear }: NoMatchProps) => {
  const wanted = query.trim();
  return (
    <section className={styles.noMatch}>
      <div>
        <h2>No lessons match</h2>
        <p>
          Nothing matches {wanted ? <span lang="ja">&quot;{wanted}&quot;</span> : 'these filters'}.
          Try fewer words, or other filters.
        </p>
        <Button onClick={onClear}>Clear search and filters</Button>
      </div>
      <div className={styles.searchNote}>
        <strong>Search looks at titles only</strong>
        <p>Titles are the original Japanese ones, so search in Japanese: kanji or kana.</p>
      </div>
    </section>
  );
};
