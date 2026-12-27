import { useState } from 'react';
import type { BookLesson, LessonStep } from '../../api/types';
import { BookPlayer } from './BookPlayer';
import { BookReader } from './BookReader';
import { LessonFooter } from './LessonFooter';
import { LessonFrame } from './LessonFrame';
import { BookHeader } from './LessonHeader';
import { useLessonProgress } from './useLessonProgress';

const STEPS: LessonStep[] = ['listen', 'read'];

interface BookViewProps {
  lesson: BookLesson;
}

/** A Tadoku book with its own narration, shown unmodified: no furigana, lookup or translation. */
export const BookView = ({ lesson }: BookViewProps) => {
  const progress = useLessonProgress(lesson, STEPS);
  // Here, so that they are kept while listening.
  const [spread, setSpread] = useState(0);
  const [zoom, setZoom] = useState(1);
  const { book } = lesson;

  return (
    <LessonFrame
      steps={STEPS}
      progress={progress}
      title={lesson.title}
      header={<BookHeader lesson={lesson} />}
      intro="Listen to the narration first. The pages stay hidden until the Read step."
      centred
      player={(layout) => <BookPlayer url={book.audio_url} layout={layout} />}
      footer={<LessonFooter lesson={lesson} linkText="Book on tadoku.org" />}
    >
      {(frame) => (
        <BookReader
          lesson={lesson}
          progress={progress}
          spread={spread}
          onSpreadChange={setSpread}
          zoom={zoom}
          onZoomChange={setZoom}
          frame={frame}
        />
      )}
    </LessonFrame>
  );
};
