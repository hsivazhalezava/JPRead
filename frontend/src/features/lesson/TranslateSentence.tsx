import type { Sentence, SentenceFeedback } from '../../api/types';
import { RubyText } from '../../components/RubyText';
import styles from './TranslateStep.module.css';

const MAX_LENGTH = 1000; // as in backend/digest/api/schemas.py

interface TranslateSentenceProps {
  sentence: Sentence;
  furigana: boolean;
  answer: string;
  onAnswerChange: (answer: string) => void;
  revealed: boolean;
  onReveal: () => void;
  feedback: SentenceFeedback | undefined;
}

export const TranslateSentence = ({
  sentence,
  furigana,
  answer,
  onAnswerChange,
  revealed,
  onReveal,
  feedback,
}: TranslateSentenceProps) => {
  const { index } = sentence;
  return (
    <li>
      <p
        lang="ja"
        className={furigana ? styles.japanese : `${styles.japanese} ${styles.noFurigana}`}
      >
        {sentence.tokens.length === 0 && sentence.ja}
        {sentence.tokens.map((token, i) => (
          <RubyText key={i} spans={token.ruby} />
        ))}
      </p>
      <label>
        Your translation of sentence {index}
        <textarea
          className={styles.input}
          rows={2}
          maxLength={MAX_LENGTH}
          value={answer}
          onChange={(event) => onAnswerChange(event.target.value)}
        />
      </label>
      {feedback && (
        <p>
          <strong>{feedback.meaning_ok ? 'Meaning correct.' : 'Meaning changed.'}</strong>{' '}
          {feedback.comment}
        </p>
      )}
      {revealed ? (
        <p>Reference: {sentence.en ?? 'none for this sentence'}</p>
      ) : (
        <button
          type="button"
          aria-label={`Reveal reference for sentence ${index}`}
          onClick={onReveal}
        >
          Reveal
        </button>
      )}
    </li>
  );
};
