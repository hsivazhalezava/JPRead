import { useState } from 'react';
import type { Sentence } from '../../api/types';
import { PlayerFrame } from './PlayerFrame';

interface PlayerProps {
  sentences: Sentence[];
  current: number; // position in sentences, from 0
  onCurrentChange: (current: number) => void;
  credit: string | null;
}

/** For lessons with one recording per sentence. */
export const Player = ({ sentences, current, onCurrentChange, credit }: PlayerProps) => {
  const [playing, setPlaying] = useState(false);
  const [single, setSingle] = useState(false);
  const last = sentences.length - 1;
  const sentence = sentences[current];

  const onEnded = () => {
    if (!single && current < last) {
      onCurrentChange(current + 1);
      return;
    }
    setPlaying(false);
    if (!single) onCurrentChange(0); // the next Play starts from the beginning
  };

  return (
    <PlayerFrame
      audioProps={{ src: sentence?.audio_url ?? undefined, onEnded }}
      playing={playing}
      onPlayingChange={setPlaying}
      back={{
        label: 'Previous sentence',
        disabled: current === 0,
        onClick: () => onCurrentChange(current - 1),
      }}
      forward={{
        label: 'Next sentence',
        disabled: current === last,
        onClick: () => onCurrentChange(current + 1),
      }}
      position={{
        min: 1,
        max: sentences.length,
        value: current + 1,
        text: `Sentence ${current + 1} of ${sentences.length}`,
        onChange: (value) => onCurrentChange(value - 1),
      }}
      arrows="change sentence"
      options={
        <label>
          <input
            type="checkbox"
            checked={single}
            onChange={(event) => setSingle(event.target.checked)}
          />{' '}
          Stop after each sentence
        </label>
      }
      notes={
        <>
          {sentence?.check_reading && <strong>Check reading</strong>}
          {credit && <span lang="ja">{credit}</span>}
        </>
      }
    />
  );
};
