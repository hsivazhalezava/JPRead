import { useParams } from 'react-router';
import { apiPaths } from '../../api/paths';
import type { Making } from '../../api/types';
import { LoadState } from '../../components/LoadState';
import { Page } from '../../components/Page';
import { useGet } from '../../hooks/useGet';
import { classNames } from '../../utils/classNames';
import { MakingHeader } from './MakingHeader';
import styles from './MakingPage.module.css';
import { MakingTexts } from './MakingTexts';
import { Pipeline } from './Pipeline';

export const MakingPage = () => {
  const { runId = '' } = useParams();
  const { data, error, reload } = useGet<Making>(apiPaths.making(runId));
  if (!data) {
    return (
      <Page>
        <LoadState error={error} onRetry={reload} />
      </Page>
    );
  }

  // A book has none, and neither has a run that stopped before it picked a text.
  const hasTexts = data.source_text !== null;
  return (
    <div className={styles.screen}>
      <MakingHeader making={data} />
      <div className={classNames(styles.body, hasTexts && styles.beside)}>
        <section aria-labelledby="pipeline" className={styles.pipeline}>
          <h2 id="pipeline">Steps</h2>
          <Pipeline making={data} />
        </section>
        {data.source_text !== null && (
          <section aria-label="Texts" className={styles.texts}>
            <MakingTexts key={data.run.id} making={data} sourceText={data.source_text} />
          </section>
        )}
      </div>
    </div>
  );
};
