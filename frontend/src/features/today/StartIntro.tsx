import type { AppStatus } from '../../api/types';
import { formatDay } from '../../utils/format';
import styles from './Today.module.css';

interface StartIntroProps {
  date: string;
  hasLesson: boolean;
  /** The app's status if the chosen source still needs something. */
  missingFrom: AppStatus | null;
}

export const StartIntro = ({ date, hasLesson, missingFrom }: StartIntroProps) => {
  const { title, lead } = missingFrom ? setupTexts(missingFrom) : startTexts(hasLesson);
  return (
    <>
      <p className={styles.meta}>Today · {formatDay(date)}</p>
      <h1 className={styles.heading}>{title}</h1>
      <p className={styles.lead}>{lead}</p>
    </>
  );
};

interface Texts {
  title: string;
  lead: string;
}

const startTexts = (hasLesson: boolean): Texts => {
  return hasLesson
    ? {
        title: 'Make another lesson',
        lead: "Today's lesson stays in your Library. Pick a source for one more.",
      }
    : {
        title: 'No lesson for today yet',
        lead: "Pick a source and make today's lesson. It takes a few minutes.",
      };
};

const setupTexts = ({ setup }: AppStatus): Texts => {
  if (setup.missing.length === 0) {
    return {
      title: 'An AI key is needed',
      lead: 'Everything else is ready. Add a key to start making lessons. Tadoku books work without one.',
    };
  }
  return {
    title: setup.state === 'failed' ? 'A download failed' : 'Getting ready',
    lead: 'Some things are still missing. Lessons can be made once the dictionary, the JLPT word list and the AI key are ready. The Wikinews archive is needed only for Wikinews lessons, and the SCP stories only for SCP lessons. Tadoku books need none of this.',
  };
};
