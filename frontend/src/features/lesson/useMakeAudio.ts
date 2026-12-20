import { post } from '../../api/client';
import { apiPaths } from '../../api/paths';
import type { Lesson } from '../../api/types';
import { useAction } from '../../hooks/useAction';

export interface MakeAudio {
  busy: boolean;
  error: string | null;
  make: () => void;
}

/** Makes the audio a lesson does not have. The server has no progress to report meanwhile. */
export const useMakeAudio = (
  lessonId: string,
  onLessonChange: (lesson: Lesson) => void,
): MakeAudio => {
  const { busy, error, run } = useAction();
  const make = () =>
    void run(async () => onLessonChange(await post<Lesson>(apiPaths.lessonAudio(lessonId))));
  return { busy, error, make };
};
