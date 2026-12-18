import { useEffect, useRef, useState } from 'react';
import type { Sentence } from '../../api/types';
import styles from './Player.module.css';

const SPEEDS = [0.75, 1, 1.25];

interface PlayerProps {
  sentences: Sentence[];
  current: number; // position in sentences, from 0
  onCurrentChange: (current: number) => void;
  credit: string | null;
}

const TYPING = 'textarea, select, input:not([type=checkbox], [type=range])';
const USES_SPACE = 'button, summary, [role=button], input[type=checkbox]';

const within = (target: EventTarget | null, selector: string): boolean => {
  return target instanceof Element && target.closest(selector) !== null;
};

export const Player = ({ sentences, current, onCurrentChange, credit }: PlayerProps) => {
  const audio = useRef<HTMLAudioElement>(null);
  const [playing, setPlaying] = useState(false);
  const [single, setSingle] = useState(false);
  const [speed, setSpeed] = useState(1);
  const last = sentences.length - 1;
  const sentence = sentences[current];
  const url = sentence?.audio_url ?? undefined;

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
      if (!(error instanceof DOMException && error.name === 'AbortError')) setPlaying(false);
    });
  }, [playing, url]);

  // A clicked button keeps the focus, but Space should still play. Only for someone who moves
  // through the page with Tab does Space belong to the focused button.
  const tabbing = useRef(false);
  useEffect(() => {
    const onPointerDown = () => {
      tabbing.current = false;
    };
    window.addEventListener('pointerdown', onPointerDown, true);
    return () => window.removeEventListener('pointerdown', onPointerDown, true);
  }, []);

  useEffect(() => {
    const onKeyDown = (event: KeyboardEvent) => {
      if (event.key === 'Tab') tabbing.current = true;
      if (event.ctrlKey || event.metaKey || event.altKey) return;
      if (within(event.target, TYPING)) return;
      const step = SPEEDS.indexOf(speed);
      switch (event.key) {
        case ' ':
          if (tabbing.current && within(event.target, USES_SPACE)) return;
          setPlaying(!playing);
          break;
        case 'ArrowLeft':
          onCurrentChange(Math.max(0, current - 1));
          break;
        case 'ArrowRight':
          onCurrentChange(Math.min(last, current + 1));
          break;
        case '-':
          setSpeed(SPEEDS[step - 1] ?? speed);
          break;
        case '+':
        case '=':
          setSpeed(SPEEDS[step + 1] ?? speed);
          break;
        default:
          return;
      }
      event.preventDefault();
      event.stopPropagation();
    };
    // Capture: before the focused word or the position slider handles the key itself.
    window.addEventListener('keydown', onKeyDown, true);
    return () => window.removeEventListener('keydown', onKeyDown, true);
  }, [current, last, onCurrentChange, playing, speed]);

  const onEnded = () => {
    if (!single && current < last) {
      onCurrentChange(current + 1);
      return;
    }
    setPlaying(false);
    if (!single) onCurrentChange(0); // the next Play starts from the beginning
  };

  const position = `Sentence ${current + 1} of ${sentences.length}`;
  return (
    <section className={styles.player} aria-label="Player">
      <audio ref={audio} src={url} preload="auto" onEnded={onEnded} data-testid="audio" />
      <div className={styles.controls}>
        <button type="button" disabled={current === 0} onClick={() => onCurrentChange(current - 1)}>
          Previous sentence
        </button>
        <button type="button" onClick={() => setPlaying(!playing)}>
          {playing ? 'Pause' : 'Play'}
        </button>
        <button
          type="button"
          disabled={current === last}
          onClick={() => onCurrentChange(current + 1)}
        >
          Next sentence
        </button>
        <label>
          <input
            type="checkbox"
            checked={single}
            onChange={(event) => setSingle(event.target.checked)}
          />{' '}
          One sentence at a time
        </label>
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
          min={1}
          max={sentences.length}
          value={current + 1}
          aria-label="Position"
          aria-valuetext={position}
          onChange={(event) => onCurrentChange(Number(event.target.value) - 1)}
        />
        <span>{position}</span>
        {sentence?.check_reading && <strong>Check reading</strong>}
        {credit && <span lang="ja">{credit}</span>}
      </div>
      <small>
        Keys: Space plays or pauses, Left and Right change sentence, - and + change speed.
      </small>
    </section>
  );
};
