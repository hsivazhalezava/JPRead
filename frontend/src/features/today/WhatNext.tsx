import { Source, type RunSource } from '../../api/types';
import { Card } from '../../components/Card';
import { sourceLabel } from '../../utils/format';

interface WhatNextProps {
  source: RunSource;
  level: string | null;
}

export const WhatNext = ({ source, level }: WhatNextProps) => {
  return (
    <Card>
      <h2>What happens next</h2>
      {source === Source.TADOKU ? (
        <ol>
          <li>A Tadoku book is picked that has not been read yet.</li>
          <li>The book and its recording are downloaded, and shown as published.</li>
        </ol>
      ) : (
        <>
          <ol>
            <li>
              A text is picked from {sourceLabel(source)}, and split into parts if it is long.
            </li>
            {level === 'N1' ? (
              <li>It is not rewritten: N1 lessons use the published text.</li>
            ) : (
              <li>
                It is rewritten at about your level. Each draft is checked for facts, level and
                fidelity to the original, and rewritten if a check fails.
              </li>
            )}
            <li>Translations, furigana and audio are added.</li>
          </ol>
          <p>This takes a few minutes. You can leave the page; the lesson keeps going.</p>
        </>
      )}
    </Card>
  );
};
