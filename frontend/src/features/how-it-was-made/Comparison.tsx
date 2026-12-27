import { RunStatus, type Making } from '../../api/types';
import { Columns } from '../../components/Columns';
import { runSourceLabel } from '../../utils/format';
import { paragraphRows, textParagraphs } from '../../utils/paragraphs';
import styles from './Comparison.module.css';
import { ViewHeader } from './ViewHeader';

interface ComparisonProps {
  making: Making;
  original: string;
}

/** Nothing is highlighted: a rewrite changes nearly every sentence. */
export const Comparison = ({ making: { run, drafts }, original }: ComparisonProps) => {
  const paragraphs = textParagraphs(original);
  if (run.target_level === 'N1') {
    return (
      <div className={styles.single}>
        <ViewHeader title="Original text" meta="At N1 the original text is the lesson text." />
        <Paragraphs texts={paragraphs} />
      </div>
    );
  }
  const final = drafts.find((draft) => draft.chosen);
  const level = final?.grade?.estimated_level;
  const rows = final
    ? paragraphRows(paragraphs, textParagraphs(final.text))
    : [{ left: paragraphs, right: [] }];
  return (
    <>
      <ViewHeader
        title="Original and final"
        meta={final && 'Changes are not marked: nearly every sentence changes.'}
      />
      <div className={styles.names}>
        <Columns>
          <h3>Original, {runSourceLabel(run.source)}</h3>
          <h3>Final{level && `, about ${level}`}</h3>
        </Columns>
      </div>
      {rows.map((row, i) => (
        <Columns key={i}>
          <Paragraphs texts={row.left} />
          {final ? (
            <Paragraphs texts={row.right} />
          ) : (
            <p className={styles.none}>{noFinalText(run.status)}</p>
          )}
        </Columns>
      ))}
    </>
  );
};

const noFinalText = (status: RunStatus): string => {
  switch (status) {
    case RunStatus.RUNNING:
      return 'No final text yet: the lesson is still being made.';
    case RunStatus.READY:
      return 'No final text is stored.';
    default:
      return 'No final text: the run stopped before it was made.';
  }
};

interface ParagraphsProps {
  texts: string[];
}

const Paragraphs = ({ texts }: ParagraphsProps) => {
  return (
    <div>
      {texts.map((text, i) => (
        <p key={i} lang="ja" className={styles.text}>
          {text}
        </p>
      ))}
    </div>
  );
};
