import { apiPaths } from '../../api/paths';
import type { GlossaryItem, GrammarNote, Meaning, MeaningSource, Token } from '../../api/types';
import { Button } from '../../components/Button';
import { IconButton } from '../../components/IconButton';
import { useGet } from '../../hooks/useGet';
import { classNames } from '../../utils/classNames';
import { isAbove } from '../../utils/levels';
import { CloseIcon } from '../../components/CloseIcon';
import type { WordLists } from './useWordLists';
import styles from './WordCard.module.css';
import { WordToggles } from './WordToggles';

/** In characters. A longer meaning does not fit in the regular card. */
const LONG_MEANING = 100;
/** In characters. A longer word gets a smaller font. */
const LONG_WORD = 6;

/** Whether a word counts as hard at the lesson's level. Older lessons do not mark content words. */
const countsAsHard = (
  { level, is_content_word }: Token,
  target: string,
  inGlossary: boolean,
): boolean => (level === null ? is_content_word || inGlossary : isAbove(level, target));

interface WordCardProps {
  token: Token;
  /** Of the lesson. */
  targetLevel: string;
  glossaryItem: GlossaryItem | undefined;
  /** The notes whose phrase has this word. */
  grammarNotes: GrammarNote[];
  onOpenNote: (note: GrammarNote) => void;
  wordLists: WordLists;
  /** Only for a card that stays open. */
  onClose: (() => void) | undefined;
}

export const WordCard = ({
  token,
  targetLevel,
  glossaryItem,
  grammarNotes,
  onOpenNote,
  wordLists,
  onClose,
}: WordCardProps) => {
  const { dictionary_form: word, reading, level } = token;
  const hard = countsAsHard(token, targetLevel, glossaryItem !== undefined);
  const levelText = level ? `about ${level}` : hard && 'not in the word list';
  const meaning = glossaryItem ? (
    <MeaningText meaning={glossaryItem.meaning} source={glossaryItem.meaning_source} />
  ) : (
    <DictionaryMeaning word={word} reading={reading} />
  );
  // Without a level or a note, the meaning takes their place beside the buttons.
  const hasFacts = Boolean(levelText) || grammarNotes.length > 0;
  const listError = wordLists.saved.error ?? wordLists.known.error;
  return (
    <span className={styles.card} data-large-card={grammarNotes.length > 0 || undefined}>
      <span className={styles.head}>
        <strong
          lang="ja"
          className={classNames(styles.word, word.length > LONG_WORD && styles.long)}
        >
          {word}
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
        {reading}
      </span>
      {hasFacts && meaning}
      <span className={styles.foot}>
        <span className={styles.facts}>
          {!hasFacts && meaning}
          {levelText && <span className={styles.level}>JLPT: {levelText}</span>}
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
        </span>
        <WordToggles word={word} reading={reading} canKnow={hard} wordLists={wordLists} />
      </span>
      {listError && (
        <span role="alert" className={styles.error}>
          {listError}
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
  if (!data) return <span className={styles.muted}>Looking up the meaning...</span>;
  return <MeaningText meaning={data.meaning} source={data.meaning_source} />;
};

interface MeaningTextProps {
  meaning: string | null;
  source: MeaningSource | null;
}

const MeaningText = ({ meaning, source }: MeaningTextProps) => {
  if (meaning === null) {
    return <span className={styles.muted}>No meaning found in the dictionary.</span>;
  }
  return (
    <span data-large-card={meaning.length > LONG_MEANING || undefined}>
      {meaning}
      {source !== 'llm' && <small> (JMdict)</small>}
    </span>
  );
};
