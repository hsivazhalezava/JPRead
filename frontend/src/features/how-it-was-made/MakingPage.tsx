import { Link, useParams } from 'react-router';
import type { Making, RunStatus } from '../../api/types';
import { Source } from '../../api/types';
import { LoadState } from '../../components/LoadState';
import { useGet } from '../../hooks/useGet';
import { count, formatDate, formatDateTime } from '../../utils/format';
import { DraftCard } from './DraftCard';
import styles from './MakingPage.module.css';
import { RequestTable } from './RequestTable';

const STATUS_NAMES: Record<RunStatus, string> = {
  running: 'in progress',
  paused_quota: 'paused until the daily limit resets',
  failed: 'failed',
  ready: 'finished',
  interrupted: 'interrupted',
};

export const MakingPage = () => {
  const { runId = '' } = useParams();
  const { data, error, reload } = useGet<Making>(`/runs/${encodeURIComponent(runId)}/making`);
  if (!data) return <LoadState error={error} onRetry={reload} />;
  const { run, article, drafts } = data;
  const isBook = run.source === Source.TADOKU;
  const final = drafts.find((draft) => draft.chosen);

  return (
    <>
      <h1>How it was made</h1>
      {data.lesson_id ? (
        <p>
          <Link to={`/lessons/${data.lesson_id}`}>Back to the lesson</Link>
        </p>
      ) : (
        <p>There is no lesson from this run.</p>
      )}
      {isBook ? (
        <p>A Tadoku book is shown unmodified, so no language model was used.</p>
      ) : (
        <p>
          Language model steps and plain code take turns: one picks an article, one rewrites it for
          the target level, and others check each draft for facts, level and meaning. A draft that
          fails a check goes back to be rewritten, with the exact problems.
        </p>
      )}
      <dl>
        <dt>Status</dt>
        <dd>
          {STATUS_NAMES[run.status]}
          {run.error && `: ${run.error}`}
        </dd>
        <dt>Started</dt>
        <dd>{formatDateTime(run.started_at)}</dd>
        {!isBook && (
          <>
            <dt>Target level</dt>
            <dd>
              {run.target_level}
              {run.mode === 'dev' && ', in dev mode (every model step uses the cheaper model)'}
            </dd>
            <dt>Drafts</dt>
            <dd>{count(drafts.length, 'draft')}</dd>
          </>
        )}
        {run.trace_url && (
          <>
            <dt>Trace</dt>
            <dd>
              <a href={run.trace_url}>View in Langfuse</a>
            </dd>
          </>
        )}
      </dl>

      {article && (
        <section>
          <h2>{isBook ? 'Book' : 'Article'}</h2>
          <p>
            {article.url ? (
              <a href={article.url} lang="ja">
                {article.title}
              </a>
            ) : (
              <span lang="ja">{article.title}</span>
            )}
            {data.part !== null && data.parts_total !== null && data.parts_total > 1 && (
              <>
                , part {data.part} of {data.parts_total}
              </>
            )}
          </p>
          <p>
            By <span lang="ja">{article.author}</span>, {article.licence}
            {article.published_on && `, originally published ${formatDate(article.published_on)}`}
          </p>
          {data.curator_reason && <p>Why this one: {data.curator_reason}</p>}
          {article.content_tags.length > 0 && <p>Tags: {article.content_tags.join(', ')}</p>}
        </section>
      )}

      {!isBook && (
        <section>
          <h2>Drafts</h2>
          {drafts.length === 0 && (
            <p>No drafts{run.target_level === 'N1' && ': N1 lessons keep the original text'}.</p>
          )}
          {drafts.map((draft, i) => (
            <DraftCard key={draft.index} draft={draft} next={drafts[i + 1]} />
          ))}
        </section>
      )}

      {data.source_text && final && (
        <section>
          <h2>Original and final</h2>
          <div className={styles.columns}>
            <section aria-label="Original">
              <h3>Original</h3>
              <p lang="ja" className={styles.text}>
                {data.source_text}
              </p>
            </section>
            <section aria-label="Final">
              <h3>Final</h3>
              <p lang="ja" className={styles.text}>
                {final.text}
              </p>
            </section>
          </div>
        </section>
      )}

      {!isBook && (
        <section>
          <h2>Models and requests</h2>
          <RequestTable calls={data.llm_calls} />
        </section>
      )}
    </>
  );
};
