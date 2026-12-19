import { post } from '../../api/client';
import { apiPaths } from '../../api/paths';
import type { Lesson } from '../../api/types';
import { Button } from '../../components/Button';
import { ErrorText } from '../../components/ErrorText';
import { useAction } from '../../hooks/useAction';

interface MissingAudioProps {
  lessonId: string;
  partial: boolean; // some sentences have audio
  onLessonChange: (lesson: Lesson) => void;
}

export const MissingAudio = ({ lessonId, partial, onLessonChange }: MissingAudioProps) => {
  const { busy, error, run } = useAction();
  const generate = () =>
    run(async () => onLessonChange(await post<Lesson>(apiPaths.lessonAudio(lessonId))));
  return (
    <section aria-label="Player">
      <p>
        {partial
          ? 'Some sentences have no audio: the audio service stopped while it was made.'
          : 'This lesson has no audio: the audio service was off when it was made.'}
      </p>
      <Button variant="primary" busy={busy} onClick={() => void generate()}>
        {busy ? 'Making audio...' : 'Generate audio'}
      </Button>
      <ErrorText error={error} />
    </section>
  );
};
