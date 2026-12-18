import { useParams } from 'react-router';
import { apiPaths } from '../../api/paths';
import type { Lesson } from '../../api/types';
import { LoadState } from '../../components/LoadState';
import { useGet } from '../../hooks/useGet';
import { LessonView } from './LessonView';

export const LessonPage = () => {
  const { lessonId = '' } = useParams();
  const { data, error, reload, setData } = useGet<Lesson>(apiPaths.lesson(lessonId));
  if (!data) return <LoadState error={error} onRetry={reload} />;
  return <LessonView key={data.id} lesson={data} onLessonChange={setData} />;
};
