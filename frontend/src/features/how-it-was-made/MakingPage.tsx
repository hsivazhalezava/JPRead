import { useParams } from 'react-router';
import { apiPaths } from '../../api/paths';
import type { Making } from '../../api/types';
import { LoadState } from '../../components/LoadState';
import { Page } from '../../components/Page';
import { useGet } from '../../hooks/useGet';
import { MakingHeader } from './MakingHeader';
import styles from './MakingPage.module.css';
import { MakingViews } from './MakingViews';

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
  return (
    <div className={styles.screen}>
      <MakingHeader making={data} />
      <MakingViews key={data.run.id} making={data} />
    </div>
  );
};
