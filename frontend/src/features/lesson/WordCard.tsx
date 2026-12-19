import { apiPaths } from '../../api/paths';
import type { GlossaryItem, Meaning, MeaningSource, Token } from '../../api/types';
import { useGet } from '../../hooks/useGet';
import { SaveWordButton } from './SaveWordButton';
import type { SavedWords } from './useSavedWords';

interface WordCardProps {
  token: Token;
  glossaryItem: GlossaryItem | undefined;
  savedWords: SavedWords;
}

export const WordCard = ({ token, glossaryItem, savedWords }: WordCardProps) => {
  return (
    <>
      <strong lang="ja">{token.dictionary_form}</strong>
      <span lang="ja">{token.reading}</span>
      {glossaryItem ? (
        <MeaningText meaning={glossaryItem.meaning} source={glossaryItem.meaning_source} />
      ) : (
        <DictionaryMeaning word={token.dictionary_form} reading={token.reading} />
      )}
      <span>{token.level ? `JLPT: about ${token.level}` : 'Not in the JLPT word list'}</span>
      <SaveWordButton
        word={token.dictionary_form}
        reading={glossaryItem?.reading ?? token.reading}
        savedWords={savedWords}
      />
      {savedWords.error && <span role="alert">{savedWords.error}</span>}
    </>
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
