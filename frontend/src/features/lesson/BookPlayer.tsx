import { useRef, useState } from 'react';
import { Button } from '../../components/Button';
import { clock } from '../../utils/format';
import { PlayerFrame } from './PlayerFrame';

const JUMP_SECONDS = 10;

interface BookPlayerProps {
  url: string;
}

/** For a book, whose narration is one recording: it moves by seconds, not by sentence. */
export const BookPlayer = ({ url }: BookPlayerProps) => {
  const audio = useRef<HTMLAudioElement>(null);
  const [playing, setPlaying] = useState(false);
  const [time, setTime] = useState(0);
  const [duration, setDuration] = useState(0); // 0 until the browser knows it
  const [failed, setFailed] = useState(false);

  const seek = (seconds: number) => {
    const to = Math.min(duration, Math.max(0, seconds));
    if (audio.current) audio.current.currentTime = to;
    setTime(to);
  };

  return (
    <PlayerFrame
      ref={audio}
      audioProps={{
        src: url,
        onLoadedMetadata: (event) => setDuration(event.currentTarget.duration),
        onError: () => setFailed(true),
        onTimeUpdate: (event) => setTime(event.currentTarget.currentTime),
        onEnded: () => {
          setPlaying(false);
          seek(0); // the next Play starts from the beginning
        },
      }}
      playing={playing}
      onPlayingChange={setPlaying}
      back={{
        label: `Back ${JUMP_SECONDS} s`,
        disabled: time === 0,
        onClick: () => seek(time - JUMP_SECONDS),
      }}
      forward={{
        label: `Forward ${JUMP_SECONDS} s`,
        disabled: time >= duration,
        onClick: () => seek(time + JUMP_SECONDS),
      }}
      position={{
        min: 0,
        max: Math.floor(duration),
        value: Math.floor(time),
        text: `${clock(time)} of ${clock(duration)}`,
        onChange: seek,
      }}
      arrows={`move ${JUMP_SECONDS} seconds`}
      notes={
        failed && (
          <span role="alert">
            The narration could not be loaded.{' '}
            <Button
              variant="link"
              onClick={() => {
                setFailed(false);
                audio.current?.load();
              }}
            >
              Try again
            </Button>
          </span>
        )
      }
    />
  );
};
