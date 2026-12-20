import { apiPaths } from '../../api/paths';
import type { GlossaryItem, Meaning, MeaningSource, Token } from '../../api/types';
import { IconButton } from '../../components/IconButton';
import { useGet } from '../../hooks/useGet';
import { CloseIcon } from './PlayerIcons';
import { SaveWordButton } from './SaveWordButton';
import type { SavedWords } from './useSavedWords';
import styles from './WordCard.module.css';

interface WordCardProps {
  token: Token;
  glossaryItem: GlossaryItem | undefined;
  savedWords: SavedWords;
  /** Only for a card that stays open. */
  onClose: (() => void) | undefined;
}

export const WordCard = ({ token, glossaryItem, savedWords, onClose }: WordCardProps) => {
  return (
    <span className={styles.card}>
      <span className={styles.head}>
        <strong lang="ja" className={styles.word}>
          {token.dictionary_form}
        </strong>
        {onClose && (
          <span className={styles.close}>
            <IconButton quiet label="Close" onClick={onClose}>
              <CloseIcon />
            </IconButton>
          </span>
        )}
      </span>
      <span lang="ja" className={styles.reading}>
        {token.reading}
      </span>
      {glossaryItem ? (
        <MeaningText meaning={glossaryItem.meaning} source={glossaryItem.meaning_source} />
      ) : (
        <DictionaryMeaning word={token.dictionary_form} reading={token.reading} />
      )}
      <span className={styles.level}>
        {token.level ? `JLPT: about ${token.level}` : 'Not in the JLPT word list'}
      </span>
      <SaveWordButton
        className={styles.save}
        word={token.dictionary_form}
        reading={glossaryItem?.reading ?? token.reading}
        savedWords={savedWords}
      />
      {savedWords.error && (
        <span role="alert" className={styles.error}>
          {savedWords.error}
        </span>
      )}
    </span>
  );
};

interface DictionaryMeaningProps {
  word: string;
  reading: string;
}

const DictionaryMeaning = ({ word, reading }: DictionaryMeaningProps) => {
  const query = new URLSearchParams({ word, reading });
  const { data, error } = useGet<Meaning>(`${apiPaths.meanings}?${query.toString()}`);
  if (error) return <span>{error}</span>;
  if (!data) return <span>Looking up...</span>;
  return <MeaningText meaning={data.meaning} source={data.meaning_source} />;
};

interface MeaningTextProps {
  meaning: string | null;
  source: MeaningSource | null;
}

const MeaningText = ({ meaning, source }: MeaningTextProps) => {
  if (meaning === null) return <span>No meaning found</span>;
  return (
    <span>
      {meaning}
      {source !== 'llm' && <small> (JMdict)</small>}
    </span>
  );
};
