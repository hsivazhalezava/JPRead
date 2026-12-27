import type { CoachVerdict, Sentence, SentenceFeedback } from '../../api/types';
import { Button } from '../../components/Button';
import { Field } from '../../components/Field';
import { FuriganaText } from '../../components/FuriganaText';
import { Notice } from '../../components/Notice';
import { RubyText } from '../../components/RubyText';
import { classNames } from '../../utils/classNames';
import styles from './TranslateStep.module.css';

const MAX_LENGTH = 1000; // as in backend/digest/api/schemas.py

const VERDICTS: Record<CoachVerdict, { title: string; mark: string; tone: 'ok' | 'warn' | 'bad' }> =
  {
    right: { title: 'Meaning correct.', mark: '✓', tone: 'ok' },
    loose: { title: 'Meaning correct, but loose.', mark: '~', tone: 'warn' },
    too_far: { title: 'Too far from the sentence.', mark: '≠', tone: 'warn' },
    wrong: { title: 'Meaning changed.', mark: '!', tone: 'bad' },
  };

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
        {/* One button in both states, so that it keeps the focus. */}
        <div className={classNames(revealed && styles.reference)}>
          <div className={styles.referenceHead}>
            {revealed && <span className={styles.name}>Reference</span>}
            <Button
              variant="link"
              className={styles.toggle}
              aria-label={`${revealed ? 'Hide' : 'Reveal'} reference for sentence ${index}`}
              onClick={() => onRevealedChange(!revealed)}
            >
              {revealed ? 'Hide' : 'Reveal reference'}
            </Button>
          </div>
          {revealed && (sentence.en ?? 'There is none for this sentence.')}
        </div>
        {feedback && (
          <Notice tone={VERDICTS[feedback.verdict].tone} className={styles.verdict}>
            <span aria-hidden="true">{VERDICTS[feedback.verdict].mark}</span>{' '}
            <strong>{VERDICTS[feedback.verdict].title}</strong>{' '}
            <span className={styles.comment}>{feedback.comment}</span>
          </Notice>
        )}
      </div>
    </li>
  );
};
