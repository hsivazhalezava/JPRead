import type { Sentence, SentenceFeedback } from '../../api/types';
import { Button } from '../../components/Button';
import { Field } from '../../components/Field';
import { FuriganaText } from '../../components/FuriganaText';
import { Notice } from '../../components/Notice';
import { RubyText } from '../../components/RubyText';
import styles from './TranslateStep.module.css';

const MAX_LENGTH = 1000; // as in backend/digest/api/schemas.py

interface TranslateSentenceProps {
  sentence: Sentence;
  furigana: boolean;
  answer: string;
  onAnswerChange: (answer: string) => void;
  revealed: boolean;
  onRevealedChange: (revealed: boolean) => void;
  feedback: SentenceFeedback | undefined;
}

export const TranslateSentence = ({
  sentence,
  furigana,
  answer,
  onAnswerChange,
  revealed,
  onRevealedChange,
  feedback,
}: TranslateSentenceProps) => {
  const { index } = sentence;
  return (
    <li className={styles.sentence}>
      <span className={styles.number}>{index}</span>
      <FuriganaText furigana={furigana} className={styles.japanese}>
        {sentence.tokens.length === 0 && sentence.ja}
        {sentence.tokens.map((token, i) => (
          <RubyText key={i} spans={token.ruby} />
        ))}
      </FuriganaText>
      <div className={styles.work}>
        <Field label={`Your translation of sentence ${index}`} labelHidden>
          {(control) => (
            <textarea
              {...control}
              rows={2}
              maxLength={MAX_LENGTH}
              placeholder="Your translation"
              value={answer}
              onChange={(event) => onAnswerChange(event.target.value)}
            />
          )}
        </Field>
        <div className={styles.below}>
          <Button
            variant="link"
            aria-label={`${revealed ? 'Hide' : 'Reveal'} reference for sentence ${index}`}
            onClick={() => onRevealedChange(!revealed)}
          >
            {revealed ? 'Hide' : 'Reveal'} reference
          </Button>
          {answer.trim() && !feedback && <span>No feedback yet</span>}
        </div>
        {revealed && (
          <div className={styles.reference}>
            <div className={styles.name}>Reference</div>
            {sentence.en ?? 'There is none for this sentence.'}
          </div>
        )}
        {feedback && (
          <Notice tone={feedback.meaning_ok ? 'ok' : 'bad'}>
            <span aria-hidden="true">{feedback.meaning_ok ? '✓' : '!'}</span>{' '}
            <strong>{feedback.meaning_ok ? 'Meaning correct.' : 'Meaning changed.'}</strong>{' '}
            {feedback.comment}
          </Notice>
        )}
      </div>
    </li>
  );
};
