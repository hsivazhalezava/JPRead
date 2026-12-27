import { useEffect, useRef } from 'react';
import type { GrammarNote, TextLesson } from '../../api/types';
import { FuriganaText } from '../../components/FuriganaText';
import { classNames } from '../../utils/classNames';
import { sourceLabel } from '../../utils/format';
import { paragraphRows, sentenceParagraphs, textParagraphs } from '../../utils/paragraphs';
import { ReadSentence } from './ReadSentence';
import styles from './ReadStep.module.css';
import { useOpenCard } from './useOpenCard';
import type { WordLists } from './useWordLists';

interface ReadTextProps {
  lesson: TextLesson;
  /** Sentence of the player, from 0. Null without audio. */
  current: number | null;
  furigana: boolean;
  /** Show the original text beside the adapted one. */
  original: boolean;
  /** Mark the phrases of the grammar notes. */
  showGrammar: boolean;
  onOpenNote: (note: GrammarNote) => void;
  wordLists: WordLists;
}

const toRows = ({ text, sentences, source_text }: TextLesson) => {
  return paragraphRows(sentenceParagraphs(text, sentences), textParagraphs(source_text));
};

export const ReadText = ({
  lesson,
  current,
  furigana,
  original,
  showGrammar,
  onOpenNote,
  wordLists,
}: ReadTextProps) => {
  const card = useOpenCard();
  const currentSentence = useRef<HTMLSpanElement>(null);
  const glossary = new Map(lesson.glossary.map((item) => [item.word, item]));
  const level = lesson.estimated_level;

  useEffect(() => {
    currentSentence.current?.scrollIntoView({ block: 'nearest' });
  }, [current]);

  return (
    <div className={classNames(styles.text, original && styles.beside)}>
      {original && (
        <div className={classNames(styles.row, styles.names)}>
          <span>Adapted{level && `, about ${level}`}</span>
          <span className={styles.original}>Original, {sourceLabel(lesson.source)}</span>
        </div>
      )}
      {toRows(lesson).map((row) => (
        <div key={row.left[0]?.[0]?.sentence.index} className={styles.row}>
          <div>
            {row.left.map((paragraph) => (
              <FuriganaText key={paragraph[0]?.sentence.index} furigana={furigana}>
                {paragraph.map(({ sentence, position, newLine }) => (
                  <span key={sentence.index}>
                    {newLine && '\n'}
                    <ReadSentence
                      ref={position === current ? currentSentence : undefined}
                      sentence={sentence}
                      targetLevel={lesson.target_level}
                      isCurrent={position === current}
                      glossary={glossary}
                      grammarNotes={lesson.grammar_notes}
                      showGrammar={showGrammar}
                      onOpenNote={onOpenNote}
                      card={card}
                      wordLists={wordLists}
                    />
                  </span>
                ))}
              </FuriganaText>
            ))}
          </div>
          {original && (
            <div className={styles.original}>
              {row.right.map((paragraph, j) => (
                <p key={j} lang="ja">
                  {paragraph}
                </p>
              ))}
            </div>
          )}
        </div>
      ))}
    </div>
  );
};
