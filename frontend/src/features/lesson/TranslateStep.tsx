import type { Sentence } from '../../api/types';
import { RubyText } from '../../components/RubyText';
import styles from './TranslateStep.module.css';
import type { TranslationWork } from './useTranslationWork';

interface TranslateStepProps {
  sentences: Sentence[];
  furigana: boolean;
  work: TranslationWork;
  onWorkChange: (work: TranslationWork) => void;
}

export const TranslateStep = ({ sentences, furigana, work, onWorkChange }: TranslateStepProps) => {
  const allRevealed = sentences.every((s) => work.revealed.includes(s.index));
  return (
    <form
      onSubmit={(event) => {
        event.preventDefault();
        onWorkChange({ ...work, revealed: sentences.map((s) => s.index) });
      }}
    >
      <p>Type an English translation for each sentence. Your text is kept in this browser only.</p>
      <ol>
        {sentences.map((sentence) => {
          const { index } = sentence;
          const revealed = work.revealed.includes(index);
          return (
            <li key={index}>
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
                  value={work.answers[index] ?? ''}
                  onChange={(event) =>
                    onWorkChange({
                      ...work,
                      answers: { ...work.answers, [index]: event.target.value },
                    })
                  }
                />
              </label>
              {revealed ? (
                <p>Reference: {sentence.en ?? 'none for this sentence'}</p>
              ) : (
                <button
                  type="button"
                  aria-label={`Reveal reference for sentence ${index}`}
                  onClick={() => onWorkChange({ ...work, revealed: [...work.revealed, index] })}
                >
                  Reveal
                </button>
              )}
            </li>
          );
        })}
      </ol>
      <button type="submit" disabled={allRevealed}>
        Submit and reveal all
      </button>
    </form>
  );
};
