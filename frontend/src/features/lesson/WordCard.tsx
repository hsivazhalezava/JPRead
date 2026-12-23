import { apiPaths } from '../../api/paths';
import type { GlossaryItem, GrammarNote, Meaning, MeaningSource, Token } from '../../api/types';
import { Button } from '../../components/Button';
import { IconButton } from '../../components/IconButton';
import { useGet } from '../../hooks/useGet';
import { CloseIcon } from './PlayerIcons';
import { SaveWordButton } from './SaveWordButton';
import type { SavedWords } from './useSavedWords';
import styles from './WordCard.module.css';

/** In characters. A longer meaning does not fit in the regular card. */
const LONG_MEANING = 100;

interface WordCardProps {
  token: Token;
  glossaryItem: GlossaryItem | undefined;
  /** The notes whose phrase has this word. */
  grammarNotes: GrammarNote[];
  onOpenNote: (note: GrammarNote) => void;
  savedWords: SavedWords;
  /** Only for a card that stays open. */
  onClose: (() => void) | undefined;
}

export const WordCard = ({
  token,
  glossaryItem,
  grammarNotes,
  onOpenNote,
  savedWords,
  onClose,
}: WordCardProps) => {
  return (
    <span className={styles.card} data-large-card={grammarNotes.length > 0 || undefined}>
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
      {grammarNotes.map((note) => (
        <Button
          key={note.pattern}
          variant="link"
          className={styles.grammar}
          onClick={() => onOpenNote(note)}
        >
          Grammar: <span lang="ja">{note.pattern}</span>
        </Button>
      ))}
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
    <span data-large-card={meaning.length > LONG_MEANING || undefined}>
      {meaning}
      {source !== 'llm' && <small> (JMdict)</small>}
    </span>
  );
};
