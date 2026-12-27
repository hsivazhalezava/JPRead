import type { WordEntry } from '../../api/types';
import styles from './WordsPage.module.css';

interface DictionaryCreditProps {
  words: WordEntry[];
}

/** Needed where meanings from JMdict are shown. Nothing if there are none. */
export const DictionaryCredit = ({ words }: DictionaryCreditProps) => {
  if (!words.some((w) => w.meaning && w.meaning_source !== 'llm')) return null;
  return (
    <p className={styles.credit}>
      Some meanings are from JMdict by the Electronic Dictionary Research and Development Group,{' '}
      <a href="https://creativecommons.org/licenses/by-sa/4.0/">CC BY-SA 4.0</a>.
    </p>
  );
};
