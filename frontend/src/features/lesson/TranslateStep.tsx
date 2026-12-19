import type { Sentence, SentenceFeedback } from '../../api/types';
import { Button } from '../../components/Button';
import { ErrorText } from '../../components/ErrorText';
import { count } from '../../utils/format';
import { TranslateSentence } from './TranslateSentence';
import type { Coach } from './useCoach';
import type { TranslationWork } from './useTranslationWork';

interface TranslateStepProps {
  sentences: Sentence[];
  furigana: boolean;
  work: TranslationWork;
  onWorkChange: (work: TranslationWork) => void;
  coach: Coach;
}

export const TranslateStep = ({
  sentences,
  furigana,
  work,
  onWorkChange,
  coach,
}: TranslateStepProps) => {
  const { answers, revealed } = work;
  const answerTo = (index: number) => answers[index] ?? '';
  const feedback = new Map<number, SentenceFeedback | undefined>(
    sentences.map(({ index }) => [index, coach.feedbackOn(index, answerTo(index))]),
  );
  const toSend = sentences
    .map((s) => s.index)
    .filter((index) => answerTo(index).trim() && !feedback.get(index));
  const allRevealed = sentences.every((s) => revealed.includes(s.index));

  return (
    <>
      <p>
        Type an English translation for each sentence. It stays in this browser until you ask for
        feedback. Then it is stored with the lesson and sent to Google Gemini&apos;s free tier,
        which may use it to improve its products.
      </p>
      <ol>
        {sentences.map((sentence) => {
          const { index } = sentence;
          return (
            <TranslateSentence
              key={index}
              sentence={sentence}
              furigana={furigana}
              answer={answerTo(index)}
              onAnswerChange={(answer) =>
                onWorkChange({ ...work, answers: { ...answers, [index]: answer } })
              }
              revealed={revealed.includes(index)}
              onReveal={() => onWorkChange({ ...work, revealed: [...revealed, index] })}
              feedback={feedback.get(index)}
            />
          );
        })}
      </ol>
      <Button
        disabled={allRevealed}
        onClick={() => onWorkChange({ ...work, revealed: sentences.map((s) => s.index) })}
      >
        Reveal all references
      </Button>{' '}
      <Button
        busy={coach.busy}
        disabled={toSend.length === 0}
        onClick={() => coach.ask(toSend, answers)}
      >
        {toSend.length > 0
          ? `Get feedback on ${count(toSend.length, 'translation')}`
          : 'Get feedback'}
      </Button>
      {coach.busy && <p role="status">Getting feedback...</p>}
      <ErrorText error={coach.error} />
    </>
  );
};
