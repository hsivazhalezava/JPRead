import { apiPaths } from '../../api/paths';
import type { GlossaryItem, GrammarNote, Meaning, MeaningSource, Token } from '../../api/types';
import { Button } from '../../components/Button';
import { IconButton } from '../../components/IconButton';
import { useGet } from '../../hooks/useGet';
import { classNames } from '../../utils/classNames';
import { isAbove } from '../../utils/levels';
import { CloseIcon } from '../../components/CloseIcon';
import type { WordLists } from './useWordLists';
import { explainForms } from './wordForms';
import styles from './WordCard.module.css';
import { WordToggles } from './WordToggles';

const GRAMMAR_PARTS_OF_SPEECH = ['particle', 'auxiliary', 'copula'];
/** In characters. A longer meaning does not fit in the regular card. */
const LONG_MEANING = 100;
/** In characters. A longer word gets a smaller font. */
const LONG_WORD = 6;

// Whether a word counts as hard at the lesson's level.
const countsAsHard = ({ level, is_content_word }: Token, target: string): boolean =>
  level === null ? is_content_word : isAbove(level, target);

interface WordCardProps {
  /** As written in the text, with its endings. */
  surface: string;
  token: Token;
  targetLevel: string;
  glossaryItem: GlossaryItem | undefined;
  grammarNotes: GrammarNote[];
  onOpenNote: (note: GrammarNote) => void;
  wordLists: WordLists;
  /** Undefined if the card shows only on hover or focus. It has no close button then. */
  onClose: (() => void) | undefined;
}

export const WordCard = ({
  surface,
  token,
  targetLevel,
  glossaryItem,
  grammarNotes,
  onOpenNote,
  wordLists,
  onClose,
}: WordCardProps) => {
  const { dictionary_form: word, reading, level, part_of_speech: partOfSpeech } = token;
  const isGrammarWord = partOfSpeech !== null && GRAMMAR_PARTS_OF_SPEECH.includes(partOfSpeech);
  const hard = countsAsHard(token, targetLevel);
  const levelText = !isGrammarWord && (level ? `about ${level}` : hard && 'not in the word list');
  const meaning = glossaryItem ? (
    <MeaningText meaning={glossaryItem.meaning} source={glossaryItem.meaning_source} />
  ) : (
    <DictionaryMeaning word={word} reading={reading} />
  );
  // Without a level, a note or forms, the meaning takes their place beside the buttons.
  const hasFacts = Boolean(levelText) || grammarNotes.length > 0 || token.forms.length > 0;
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
            <IconButton variant="quiet" size="small" label="Close" onClick={onClose}>
              <CloseIcon />
            </IconButton>
          </span>
        )}
      </span>
      <span>
        {!isGrammarWord && (
          <span lang="ja" className={styles.reading}>
            {reading}
          </span>
        )}
        {partOfSpeech && (
          <span className={styles.muted}>
            {!isGrammarWord && ' · '}
            {partOfSpeech}
          </span>
        )}
      </span>
      {hasFacts && meaning}
      {token.forms.length > 0 && (
        <span className={styles.forms}>
          <span>
            {surface !== word && (
              <span lang="ja" className={styles.surface}>
                {surface}
              </span>
            )}
            {token.forms.join(', ')}
          </span>
          {explainForms(token).map((line) => (
            <span key={line} className={styles.explanation}>
              {line}
            </span>
          ))}
        </span>
      )}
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
        {!isGrammarWord && (
          <WordToggles word={word} reading={reading} canMarkAsKnown={hard} wordLists={wordLists} />
        )}
      </span>
      {!isGrammarWord && listError && (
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
