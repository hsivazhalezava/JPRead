import { useState } from 'react';
import type { Sentence } from '../../api/types';
import { Chip } from '../../components/Chip';
import { SegmentedControl } from '../../components/SegmentedControl';
import { paragraphStarts } from '../../utils/paragraphs';
import { GoToSentence } from './GoToSentence';
import { SkippedSentences } from './MissingAudio';
import { PlayerFrame, type PlayerLayout } from './PlayerFrame';
import styles from './Player.module.css';
import { NextIcon, PreviousIcon } from './PlayerIcons';
import { SentenceBar } from './SentenceBar';
import type { MakeAudio } from './useMakeAudio';

const MODES = [
  { value: 'all', label: 'Play all' },
  { value: 'one', label: 'One sentence' },
] as const;
type Mode = (typeof MODES)[number]['value'];

interface PlayerProps {
  layout: PlayerLayout;
  text: string;
  /** At least one has audio. */
  sentences: Sentence[];
  current: number; // position in sentences, from 0
  onCurrentChange: (current: number) => void;
  credit: string | null;
  makeAudio: MakeAudio;
}

/** For lessons with one recording per sentence. It skips the sentences that have none. */
export const Player = ({
  layout,
  text,
  sentences,
  current,
  onCurrentChange,
  credit,
  makeAudio,
}: PlayerProps) => {
  const [playing, setPlaying] = useState(false);
  const [mode, setMode] = useState<Mode>('all');
  const total = sentences.length;
  const sentence = sentences[current];
  const hasAudio = (i: number) => Boolean(sentences[i]?.audio_url);
  const playable = sentences.map((_, i) => i).filter(hasAudio);
  const previous = playable.findLast((i) => i < current);
  const next = playable.find((i) => i > current);
  const missing = sentences.flatMap((s, i) => (s.audio_url ? [] : [i + 1]));

  /** The first sentence from here on that can be played. After the last one, from the start. */
  const playableFrom = (i: number) => playable.find((p) => p >= i) ?? playable[0] ?? i;
  const goTo = (i: number) => onCurrentChange(playing ? playableFrom(i) : i);
  const move = (to: number | undefined) => {
    if (to !== undefined) onCurrentChange(to);
  };
  const onPlayingChange = (on: boolean) => {
    if (on) move(playableFrom(current));
    setPlaying(on);
  };
  const onEnded = () => {
    if (mode === 'all' && next !== undefined) {
      onCurrentChange(next);
      return;
    }
    setPlaying(false);
    if (mode === 'all') onCurrentChange(0); // the next Play starts from the beginning
  };

  return (
    <PlayerFrame
      layout={layout}
      audioProps={{ src: sentence?.audio_url ?? undefined, onEnded }}
      playing={playing}
      onPlayingChange={onPlayingChange}
      back={{
        label: 'Previous sentence',
        icon: <PreviousIcon />,
        disabled: previous === undefined,
        onClick: () => move(previous),
      }}
      forward={{
        label: 'Next sentence',
        icon: <NextIcon />,
        disabled: next === undefined,
        onClick: () => move(next),
      }}
      position={{
        min: 1,
        max: total,
        value: current + 1,
        name: 'Sentence',
        now: String(current + 1),
        end: String(total),
        text: `Sentence ${current + 1} of ${total}`,
        onChange: (value) => goTo(value - 1),
      }}
      arrows="change sentence"
      jump={
        <GoToSentence current={current + 1} total={total} onGo={(number) => goTo(number - 1)} />
      }
      overview={
        <SentenceBar
          sentences={sentences}
          current={current}
          paragraphs={paragraphStarts(text, sentences)}
        />
      }
      options={
        <SegmentedControl label="Play mode" options={MODES} value={mode} onChange={setMode} />
      }
      notes={
        missing.length > 0 && (
          <SkippedSentences
            layout={layout}
            makeAudio={makeAudio}
            missing={missing}
            current={current + 1}
          />
        )
      }
      flag={
        // It keeps its place while it does not apply, so that nothing moves during playback.
        sentences.some((s) => s.check_reading) && (
          <span className={sentence?.check_reading ? undefined : styles.hidden}>
            <Chip tone="warn">Check reading</Chip>
          </span>
        )
      }
      credit={credit && <span lang="ja">{credit}</span>}
    />
  );
};
