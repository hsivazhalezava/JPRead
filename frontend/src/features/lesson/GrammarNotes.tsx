import { useEffect, useRef } from 'react';
import type { GrammarNote, Sentence } from '../../api/types';
import { Chip } from '../../components/Chip';
import { Disclosure } from '../../components/Disclosure';
import { ErrorText } from '../../components/ErrorText';
import { clauseOf } from './grammarMarks';
import { KnownGrammarButton } from './KnownGrammarButton';
import styles from './LessonNotes.module.css';
import { MarkedPhrase } from './MarkedPhrase';
import type { KnownNotes } from './useKnownGrammar';

interface GrammarNotesProps {
  notes: GrammarNote[];
  /** Of the lesson, for the clause of each note. */
  sentences: Sentence[];
  furigana: boolean;
  knownNotes: KnownNotes;
  /** The note to open and move to. */
  request: { note: GrammarNote } | null;
}

export const GrammarNotes = ({
  notes,
  sentences,
  furigana,
  knownNotes,
  request,
}: GrammarNotesProps) => {
  const requested = useRef<HTMLDetailsElement>(null);

  useEffect(() => {
    const details = requested.current;
    if (!request || !details) return;
    details.open = true;
    details.querySelector('summary')?.focus({ preventScroll: true });
    details.scrollIntoView({ block: 'nearest' });
  }, [request]);

  if (notes.length === 0) return <p>This lesson has no grammar notes.</p>;
  const clause = ({ sentence, phrase }: GrammarNote) => {
    const text = sentences.find(({ index }) => index === sentence);
    return text ? clauseOf(text, phrase) : null;
  };
  const list = notes.map((note) => ({ note, context: clause(note) }));
  return (
    <>
      <ErrorText error={knownNotes.error} />
      {notes.some(({ examples }) => examples.length > 0) && (
        <p className={styles.muted}>The examples are written by a model.</p>
      )}
      <ul className={styles.list}>
        {list.map(({ note, context }) => (
          <li key={`${note.sentence}-${note.pattern}`}>
            <Disclosure
              ref={note === request?.note ? requested : undefined}
              className={styles.note}
              summary={
                <>
                  <span className={styles.summary}>
                    <span lang="ja" className={styles.ja}>
                      {note.pattern}
                    </span>
                    <span lang="ja" className={styles.muted}>
                      {note.phrase}
                    </span>
                  </span>
                  {note.level && <Chip>about {note.level}</Chip>}
                  {knownNotes.isKnown(note.pattern) && <Chip tone="ok">Known</Chip>}
                </>
              }
            >
              {context && <MarkedPhrase text={context} phrase={note.phrase} furigana={furigana} />}
              <p className={styles.explanation}>
                {note.explanation}{' '}
                <span className={styles.muted}>In sentence {note.sentence} of the text.</span>
              </p>
              {note.examples.length > 0 && (
                <ul aria-label="Examples" className={styles.examples}>
                  {note.examples.map((example) => (
                    <li key={example.ja}>
                      <MarkedPhrase text={example} phrase={example.phrase} furigana={furigana} />
                      <p>{example.en}</p>
                    </li>
                  ))}
                </ul>
              )}
              <KnownGrammarButton pattern={note.pattern} knownNotes={knownNotes} />
            </Disclosure>
          </li>
        ))}
      </ul>
    </>
  );
};
