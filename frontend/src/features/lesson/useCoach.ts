import { useState } from 'react';
import { post } from '../../api/client';
import { apiPaths } from '../../api/paths';
import type { Lesson, SentenceFeedback } from '../../api/types';
import { useAction } from '../../hooks/useAction';

type Answers = Record<number, string>;

export interface Coach {
  /** Feedback on a sentence, if it is about the translation as it is now. */
  feedbackOn: (index: number, answer: string) => SentenceFeedback | undefined;
  /** Get feedback on these sentences, in one request. */
  ask: (indexes: number[], answers: Answers) => void;
  busy: boolean;
  error: string | null;
}

/** Feedback on translations. Use it above the steps, so that an answer is not lost between them. */
export const useCoach = (lesson: Pick<Lesson, 'id' | 'feedback'>): Coach => {
  const [feedback, setFeedback] = useState(lesson.feedback);
  const { busy, error, run } = useAction();
  return {
    feedbackOn: (index, answer) =>
      feedback.find((f) => f.sentence === index && f.translation === answer.trim()),
    ask: (indexes, answers) =>
      void run(async () => {
        const translations = indexes.map((index) => ({
          sentence: index,
          translation: answers[index] ?? '',
        }));
        setFeedback(
          await post<SentenceFeedback[]>(apiPaths.coachFeedback(lesson.id), { translations }),
        );
      }),
    busy,
    error,
  };
};
