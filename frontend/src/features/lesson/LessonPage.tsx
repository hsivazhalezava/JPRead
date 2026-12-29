import { useNavigate, useParams } from 'react-router';
import { apiPaths } from '../../api/paths';
import type { Lesson } from '../../api/types';
import { LoadState } from '../../components/LoadState';
import { Page } from '../../components/Page';
import { useGet } from '../../hooks/useGet';
import { AppRoute } from '../../utils/routes';
import { LessonView } from './LessonView';

export const LessonPage = () => {
  const { lessonId = '' } = useParams();
  const navigate = useNavigate();
  const { data, error, reload, setData } = useGet<Lesson>(apiPaths.lesson(lessonId));
  if (!data) {
    return (
      <Page>
        <LoadState error={error} onRetry={reload} />
      </Page>
    );
  }
  return (
    <LessonView
      key={data.id}
      lesson={data}
      onLessonChange={setData}
      onRemakeStarted={async () => navigate(AppRoute.TODAY)} // Today shows the progress
    />
  );
};
