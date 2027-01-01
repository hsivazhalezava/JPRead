import type { Sentence } from '../../api/types';
import { FuriganaText } from '../../components/FuriganaText';
import { RubyText } from '../../components/RubyText';
import { phraseRuns } from './grammarMarks';
import notesStyles from './LessonNotes.module.css';
import styles from './ReadStep.module.css';

interface MarkedPhraseProps {
  text: Pick<Sentence, 'ja' | 'tokens'>;
  phrase: string;
  furigana: boolean;
}

/** A short Japanese text with the phrase of a grammar pattern marked, in the colour of Read. */
export const MarkedPhrase = ({ text, phrase, furigana }: MarkedPhraseProps) => {
  return (
    <FuriganaText furigana={furigana} className={notesStyles.marked}>
      {phraseRuns(text, phrase).map(({ marked, tokens }) => (
        <span key={tokens[0]?.position} className={marked ? styles.grammar : undefined}>
          {tokens.map(({ token, position }) => (
            <RubyText key={position} spans={token.ruby} />
          ))}
        </span>
      ))}
    </FuriganaText>
  );
};
