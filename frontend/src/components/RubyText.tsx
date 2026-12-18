import type { RubySpan } from '../api/types';

interface RubyTextProps {
  spans: RubySpan[];
}

export const RubyText = ({ spans }: RubyTextProps) => {
  return spans.map((span, i) =>
    span.reading === null ? (
      span.text
    ) : (
      <ruby key={i}>
        {span.text}
        <rt>{span.reading}</rt>
      </ruby>
    ),
  );
};
