import type { Draft } from '../../api/types';
import { Columns } from '../../components/Columns';
import { runSourceLabel } from '../../utils/format';
import { paragraphRows, textParagraphs } from '../../utils/paragraphs';
import styles from './Comparison.module.css';

interface ComparisonProps {
  source: string;
  original: string;
  final: Draft;
}

/** Nothing is highlighted: a rewrite changes nearly every sentence. */
export const Comparison = ({ source, original, final }: ComparisonProps) => {
  const level = final.grade?.estimated_level;
  return (
    <>
      <div className={styles.names}>
        <Columns>
          <h3>Original, {runSourceLabel(source)}</h3>
          <h3>Final{level && `, about ${level}`}</h3>
        </Columns>
      </div>
      {paragraphRows(textParagraphs(original), textParagraphs(final.text)).map((row, i) => (
        <Columns key={i}>
          <Paragraphs texts={row.left} />
          <Paragraphs texts={row.right} />
        </Columns>
      ))}
    </>
  );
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
