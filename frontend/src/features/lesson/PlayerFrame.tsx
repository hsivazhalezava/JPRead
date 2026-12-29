import {
  useEffect,
  useEffectEvent,
  useImperativeHandle,
  useRef,
  useState,
  type AudioHTMLAttributes,
  type ReactNode,
  type Ref,
} from 'react';
import { IconButton } from '../../components/IconButton';
import { SegmentedControl } from '../../components/SegmentedControl';
import { classNames } from '../../utils/classNames';
import styles from './Player.module.css';
import { ChevronIcon, PauseIcon, PlayIcon, SoundIcon } from './PlayerIcons';
import { SPEEDS, usePlayerKeys } from './usePlayerKeys';

/** A card in Listen. In the other steps a bar at the bottom, or only the button that shows it. */
export type PlayerLayout = 'large' | 'bar';

const SPEED_OPTIONS = SPEEDS.map((value) => ({ value, label: `${value}x` }));

interface Move {
  label: string;
  icon: ReactNode;
  disabled: boolean;
  onClick: () => void;
}

interface Position {
  min: number;
  max: number;
  value: number;
  /** What it moves through, such as Sentence. */
  name: string;
  now: string;
  end: string;
  /** For a screen reader. */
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
  layout: PlayerLayout;
  /** Controls of one player only, after the speed. */
  options?: ReactNode;
  /** In the large layout, beside the position. */
  jump?: ReactNode;
  /** In the large layout, above the slider. */
  overview?: ReactNode;
  /** Messages. */
  notes?: ReactNode;
  /** Who speaks. */
  credit?: ReactNode;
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
  layout,
  options,
  jump,
  overview,
  notes,
  credit,
}: PlayerFrameProps) => {
  const audio = useRef<HTMLAudioElement>(null);
  useImperativeHandle<HTMLAudioElement | null, HTMLAudioElement | null>(ref, () => audio.current);
  const [speed, setSpeed] = useState(1);
  const [barOpen, setBarOpen] = useState(false);
  const { src } = audioProps;

  useEffect(() => {
    const element = audio.current;
    if (!element) return;
    element.preservesPitch = true;
    element.defaultPlaybackRate = speed; // a new src resets playbackRate to this
    element.playbackRate = speed;
  }, [speed]);

  const onRefused = useEffectEvent(() => onPlayingChange(false));
  useEffect(() => {
    const element = audio.current;
    if (!element) return;
    if (!playing) {
      element.pause();
      return;
    }
    element.play().catch((error: unknown) => {
      // Moving to another sentence aborts the play request of the one before.
      if (!(error instanceof DOMException && error.name === 'AbortError')) onRefused();
    });
  }, [playing, src]);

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

  const large = layout === 'large';
  // A message, such as an error, always shows the bar.
  const collapsed = !large && !barOpen && !notes;
  const buttonSize = large ? 'large' : 'medium';
  const slider = (
    <input
      type="range"
      className={styles.slider}
      min={position.min}
      max={position.max}
      value={position.value}
      aria-label="Position"
      aria-valuetext={position.text}
      onChange={(event) => position.onChange(Number(event.target.value))}
    />
  );
  const speeds = (
    <SegmentedControl label="Speed" options={SPEED_OPTIONS} value={speed} onChange={setSpeed} />
  );
  const buttons = (
    <div className={styles.buttons}>
      <IconButton
        label={back.label}
        round
        size={buttonSize}
        disabled={back.disabled}
        onClick={back.onClick}
      >
        {back.icon}
      </IconButton>
      <IconButton
        label={playing ? 'Pause' : 'Play'}
        variant="primary"
        round
        size={buttonSize}
        onClick={() => onPlayingChange(!playing)}
      >
        {playing ? <PauseIcon /> : <PlayIcon />}
      </IconButton>
      <IconButton
        label={forward.label}
        round
        size={buttonSize}
        disabled={forward.disabled}
        onClick={forward.onClick}
      >
        {forward.icon}
      </IconButton>
    </div>
  );

  // The audio element comes first in both layouts, so it stays the same one.
  return (
    <section
      className={large ? styles.large : collapsed ? styles.collapsed : styles.bar}
      aria-label="Player"
    >
      <audio ref={audio} preload="auto" data-testid="audio" {...audioProps} />
      {!large && !notes && (
        <div className={styles.toggle}>
          <IconButton
            label={barOpen ? 'Hide player' : 'Show player'}
            onClick={() => setBarOpen(!barOpen)}
          >
            {barOpen ? <ChevronIcon up={false} /> : <SoundIcon />}
          </IconButton>
        </div>
      )}
      {large && (
        <>
          <div className={styles.row}>
            <div>
              <div className={styles.name}>{position.name}</div>
              <div className={styles.now}>
                {position.now} <span className={styles.end}>/ {position.end}</span>
              </div>
            </div>
            {jump}
          </div>
          <div>
            {overview}
            {slider}
          </div>
          {notes}
          <div className={styles.controls}>
            {speeds}
            {buttons}
            <div className={styles.options}>{options}</div>
          </div>
          <div className={classNames(styles.row, styles.small)}>
            <span>{credit}</span>
            <span>Space: play or pause. Left and Right: {arrows}. - and +: speed.</span>
          </div>
        </>
      )}
      {!large && !collapsed && (
        <>
          {buttons}
          <span className={styles.position}>
            {position.name}{' '}
            <strong>
              {position.now} / {position.end}
            </strong>
          </span>
          {slider}
          {notes}
          {speeds}
          {options}
          {credit && <span className={styles.small}>{credit}</span>}
        </>
      )}
    </section>
  );
};
