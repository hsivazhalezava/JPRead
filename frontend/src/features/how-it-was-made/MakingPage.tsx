import { Link, useParams } from 'react-router';
import { apiPaths } from '../../api/paths';
import { Source, type Making } from '../../api/types';
import { Columns } from '../../components/Columns';
import { LoadState } from '../../components/LoadState';
import { useGet } from '../../hooks/useGet';
import { lessonRoute } from '../../utils/routes';
import { ArticleSection } from './ArticleSection';
import { DraftCard } from './DraftCard';
import styles from './MakingPage.module.css';
import { RequestTable } from './RequestTable';
import { RunSummary } from './RunSummary';

export const MakingPage = () => {
  const { runId = '' } = useParams();
  const { data, error, reload } = useGet<Making>(apiPaths.making(runId));
  if (!data) return <LoadState error={error} onRetry={reload} />;

  return (
    <>
      <h1>How it was made</h1>
      {data.lesson_id ? (
        <p>
          <Link to={lessonRoute(data.lesson_id)}>Back to the lesson</Link>
        </p>
      ) : (
        <p>There is no lesson from this run.</p>
      )}
      {data.run.source === Source.TADOKU ? (
        <BookMaking making={data} />
      ) : (
        <TextMaking making={data} />
      )}
    </>
  );
};

interface MakingProps {
  making: Making;
}

const BookMaking = ({ making }: MakingProps) => {
  const { run, article } = making;
  return (
    <>
      <p>A Tadoku book is shown unmodified, so no language model was used.</p>
      <RunSummary run={run} draftCount={null} />
      {article && <ArticleSection article={article} making={making} heading="Book" />}
    </>
  );
};

const TextMaking = ({ making }: MakingProps) => {
  const { run, article, drafts, source_text: sourceText } = making;
  const final = drafts.find((draft) => draft.chosen);
  return (
    <>
      <p>
        Language model steps and plain code take turns: one picks an article, one rewrites it for
        the target level, and others check each draft for facts, level and meaning. A draft that
        fails a check goes back to be rewritten, with the exact problems.
      </p>
      <RunSummary run={run} draftCount={drafts.length} />
      {article && <ArticleSection article={article} making={making} heading="Article" />}
      <section>
        <h2>Drafts</h2>
        {drafts.length === 0 && (
          <p>No drafts{run.target_level === 'N1' && ': N1 lessons keep the original text'}.</p>
        )}
        {drafts.map((draft, i) => (
          <DraftCard key={draft.index} draft={draft} next={drafts[i + 1]} />
        ))}
      </section>
      {sourceText && final && <Comparison original={sourceText} final={final.text} />}
      <section>
        <h2>Models and requests</h2>
        <RequestTable calls={making.llm_calls} />
      </section>
    </>
  );
};

interface ComparisonProps {
  original: string;
  final: string;
}

const Comparison = ({ original, final }: ComparisonProps) => {
  return (
    <section>
      <h2>Original and final</h2>
      <Columns>
        <section aria-label="Original">
          <h3>Original</h3>
          <p lang="ja" className={styles.text}>
            {original}
          </p>
        </section>
        <section aria-label="Final">
          <h3>Final</h3>
          <p lang="ja" className={styles.text}>
            {final}
          </p>
        </section>
      </Columns>
    </section>
  );
};
