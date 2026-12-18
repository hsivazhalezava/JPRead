import type { GrammarNote } from '../../api/types';

interface GrammarNotesProps {
  notes: GrammarNote[];
}

export const GrammarNotes = ({ notes }: GrammarNotesProps) => {
  if (notes.length === 0) return null;
  return (
    <section>
      <h2>Grammar</h2>
      <dl>
        {notes.map((note, i) => (
          <div key={i}>
            <dt lang="ja">{note.pattern}</dt>
            <dd>
              {note.explanation} In sentence {note.sentence}: <q lang="ja">{note.phrase}</q>
            </dd>
          </div>
        ))}
      </dl>
    </section>
  );
};
