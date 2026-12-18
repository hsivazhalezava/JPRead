import {
  useEffect,
  useImperativeHandle,
  useRef,
  useState,
  type AudioHTMLAttributes,
  type ReactNode,
  type Ref,
} from 'react';
import styles from './Player.module.css';
import { SPEEDS, usePlayerKeys } from './usePlayerKeys';

interface Move {
  label: string;
  disabled: boolean;
  onClick: () => void;
}

interface Position {
  min: number;
  max: number;
  value: number;
  text: string;
  onChange: (value: number) => void;
}

interface PlayerFrameProps {
  /** The audio element, for a player that seeks in it. */
  ref?: Ref<HTMLAudioElement | null>;
  audioProps: Pick<
    AudioHTMLAttributes<HTMLAudioElement>,
    'src' | 'onEnded' | 'onError' | 'onTimeUpdate' | 'onLoadedMetadata'
  >;
  playing: boolean;
  onPlayingChange: (playing: boolean) => void;
  back: Move;
  forward: Move;
  position: Position;
  /** What Left and Right do, for the line about the keys. */
  arrows: string;
  /** Controls of one player only, after the buttons. */
  options?: ReactNode;
  /** Shown after the position. */
  notes?: ReactNode;
}

/** The controls every lesson has, whatever its source. The players decide what a step is. */
export const PlayerFrame = ({
  ref,
  audioProps,
  playing,
  onPlayingChange,
  back,
  forward,
  position,
  arrows,
  options,
  notes,
}: PlayerFrameProps) => {
  const audio = useRef<HTMLAudioElement>(null);
  useImperativeHandle<HTMLAudioElement | null, HTMLAudioElement | null>(ref, () => audio.current);
  const [speed, setSpeed] = useState(1);
  const { src } = audioProps;

  useEffect(() => {
    const element = audio.current;
    if (!element) return;
    element.preservesPitch = true;
    element.defaultPlaybackRate = speed; // a new src resets playbackRate to this
    element.playbackRate = speed;
  }, [speed]);

  useEffect(() => {
    const element = audio.current;
    if (!element) return;
    if (!playing) {
      element.pause();
      return;
    }
    element.play().catch((error: unknown) => {
      // Moving to another sentence aborts the play request of the one before.
      if (!(error instanceof DOMException && error.name === 'AbortError')) onPlayingChange(false);
    });
  }, [playing, src, onPlayingChange]);

  const step = SPEEDS.indexOf(speed);
  usePlayerKeys({
    toggle: () => onPlayingChange(!playing),
    back: () => {
      if (!back.disabled) back.onClick();
    },
    forward: () => {
      if (!forward.disabled) forward.onClick();
    },
    slower: () => setSpeed(SPEEDS[step - 1] ?? speed),
    faster: () => setSpeed(SPEEDS[step + 1] ?? speed),
  });

  return (
    <section className={styles.player} aria-label="Player">
      <audio ref={audio} preload="auto" data-testid="audio" {...audioProps} />
      <div className={styles.controls}>
        <button type="button" disabled={back.disabled} onClick={back.onClick}>
          {back.label}
        </button>
        <button type="button" onClick={() => onPlayingChange(!playing)}>
          {playing ? 'Pause' : 'Play'}
        </button>
        <button type="button" disabled={forward.disabled} onClick={forward.onClick}>
          {forward.label}
        </button>
        {options}
        <span role="group" aria-label="Speed">
          Speed{' '}
          {SPEEDS.map((s) => (
            <button key={s} type="button" aria-pressed={s === speed} onClick={() => setSpeed(s)}>
              {s}x
            </button>
          ))}
        </span>
      </div>
      <div className={styles.controls}>
        <input
          type="range"
          min={position.min}
          max={position.max}
          value={position.value}
          aria-label="Position"
          aria-valuetext={position.text}
          onChange={(event) => position.onChange(Number(event.target.value))}
        />
        <span>{position.text}</span>
        {notes}
      </div>
      <small>Keys: Space plays or pauses, Left and Right {arrows}, - and + change speed.</small>
    </section>
  );
};
