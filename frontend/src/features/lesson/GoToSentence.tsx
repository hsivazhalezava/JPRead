import { useState } from 'react';
import styles from './Player.module.css';

interface GoToSentenceProps {
  current: number; // from 1
  total: number;
  onGo: (sentence: number) => void;
}

/** Goes there on Enter or when the field is left, not after the first digit of two. */
export const GoToSentence = ({ current, total, onGo }: GoToSentenceProps) => {
  const [typed, setTyped] = useState<string | null>(null);
  const go = () => {
    const sentence = Math.round(Number(typed));
    if (typed) onGo(Math.min(total, Math.max(1, sentence)));
    setTyped(null);
  };
  return (
    <label className={styles.goTo}>
      Go to sentence
      <input
        type="number"
        min={1}
        max={total}
        value={typed ?? current}
        onChange={(event) => setTyped(event.target.value)}
        onFocus={(event) => event.target.select()}
        onBlur={go}
        onKeyDown={(event) => {
          if (event.key === 'Enter') go();
        }}
      />
    </label>
  );
};
