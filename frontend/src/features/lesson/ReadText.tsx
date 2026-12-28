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
  /** Index of the sentence in the player. Null if the lesson has no audio. */
  current: number | null;
  furigana: boolean;
  showOriginal: boolean;
  highlightGrammar: boolean;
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
  showOriginal,
  highlightGrammar,
  onOpenNote,
  wordLists,
}: ReadTextProps) => {
  const openCard = useOpenCard();
  const currentSentence = useRef<HTMLSpanElement>(null);
  const glossary = new Map(lesson.glossary.map((item) => [item.word, item]));
  const level = lesson.estimated_level;

  useEffect(() => {
    currentSentence.current?.scrollIntoView({ block: 'nearest' });
  }, [current]);

  return (
    <div className={classNames(styles.text, showOriginal && styles.beside)}>
      {showOriginal && (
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
                {paragraph.map(({ sentence, position, startsNewLine }) => (
                  <span key={sentence.index}>
                    {startsNewLine && '\n'}
                    <ReadSentence
                      ref={position === current ? currentSentence : undefined}
                      sentence={sentence}
                      targetLevel={lesson.target_level}
                      isCurrent={position === current}
                      glossary={glossary}
                      grammarNotes={lesson.grammar_notes}
                      highlightGrammar={highlightGrammar}
                      onOpenNote={onOpenNote}
                      openCard={openCard}
                      wordLists={wordLists}
                    />
                  </span>
                ))}
              </FuriganaText>
            ))}
          </div>
          {showOriginal && (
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
