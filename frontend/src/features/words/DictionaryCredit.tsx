import type { WordEntry } from '../../api/types';

interface DictionaryCreditProps {
  words: WordEntry[];
}

/** Needed where meanings from JMdict are shown. Nothing if there are none. */
export const DictionaryCredit = ({ words }: DictionaryCreditProps) => {
  if (!words.some((w) => w.meaning && w.meaning_source !== 'llm')) return null;
  return (
    <p>
      Some meanings are from JMdict by the Electronic Dictionary Research and Development Group,{' '}
      <a href="https://creativecommons.org/licenses/by-sa/4.0/">CC BY-SA 4.0</a>.
    </p>
  );
};
