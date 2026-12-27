import { useEffect, useEffectEvent, useMemo, useRef } from 'react';
import type { BookLesson } from '../../api/types';
import { Button } from '../../components/Button';
import { Field } from '../../components/Field';
import { IconButton } from '../../components/IconButton';
import { LoadState } from '../../components/LoadState';
import { BookPages } from './BookPages';
import styles from './BookReader.module.css';
import { ExitFullScreenIcon, FullScreenIcon } from './PlayerIcons';
import { makeSpreads, spreadLabel } from './spreads';
import type { StepPanelFrame } from './StepPanel';
import { useFullScreen } from './useFullScreen';
import type { LessonProgress } from './useLessonProgress';
import { usePdf } from './usePdf';
import { ZOOM_LEVELS } from './zoom';

interface BookReaderProps {
  lesson: BookLesson;
  progress: Pick<LessonProgress, 'done' | 'finish' | 'busy'>;
  /** The open spread, from 0. */
  spread: number;
  onSpreadChange: (spread: number) => void;
  /** One of ZOOM_LEVELS. */
  zoom: number;
  onZoomChange: (zoom: number) => void;
  frame: StepPanelFrame;
}

/** The book as published, two pages at a time. The pages and controls fill the window, and the
 *  credits are under them. */
export const BookReader = ({
  lesson,
  progress,
  spread,
  onSpreadChange,
  zoom,
  onZoomChange,
  frame,
}: BookReaderProps) => {
  const { footer, focusOnOpen } = frame;
  const book = usePdf(lesson.book.pdf_url);
  const pdf = book.status === 'open' ? book.pdf : null;
  const pageCount = pdf?.pageCount ?? 0;
  // The same arrays while the book is open: BookPages draws again when its pages change.
  const spreads = useMemo(() => makeSpreads(pageCount), [pageCount]);
  const pages = spreads[spread];

  const reader = useRef<HTMLDivElement>(null);
  useEffect(() => {
    if (focusOnOpen) reader.current?.focus();
  }, [focusOnOpen]);
  const fullScreen = useFullScreen(reader);

  const turn = (to: number) => {
    if (to < 0 || to >= spreads.length) return;
    onSpreadChange(to);
    // The button for this direction is about to be disabled, and would lose the focus.
    const atEnd = to === 0 || to === spreads.length - 1;
    if (atEnd && document.activeElement instanceof HTMLButtonElement) reader.current?.focus();
  };
  usePageKeys(
    () => turn(spread - 1),
    () => turn(spread + 1),
  );

  return (
    <div ref={reader} tabIndex={-1} data-own-arrows="" className={styles.reader}>
      <div className={styles.book}>
        {pdf && pages ? (
          <BookPages pdf={pdf} pages={pages} label={spreadLabel(pages, pageCount)} zoom={zoom} />
        ) : (
          <div className={styles.loading}>
            <LoadState
              error={
                book.status === 'failed' ? `The book could not be opened: ${book.error}` : null
              }
              onRetry={book.retry}
            />
          </div>
        )}
        <div className={styles.controls}>
          {pages && (
            <>
              <div className={styles.tools}>
                <ZoomButtons zoom={zoom} onZoomChange={onZoomChange} />
                {fullScreen.toggle && (
                  <IconButton
                    label={fullScreen.on ? 'Exit full screen' : 'Full screen'}
                    onClick={fullScreen.toggle}
                  >
                    {fullScreen.on ? <ExitFullScreenIcon /> : <FullScreenIcon />}
                  </IconButton>
                )}
              </div>
              <nav aria-label="Pages" className={styles.turn}>
                <Button
                  title="Left or Page Up"
                  disabled={spread === 0}
                  onClick={() => turn(spread - 1)}
                >
                  Previous
                </Button>
                <Field label="Go to page" labelHidden>
                  {(control) => (
                    <select
                      {...control}
                      value={spread}
                      onChange={(event) => turn(Number(event.target.value))}
                    >
                      {spreads.map((shown, i) => (
                        <option key={shown[0]} value={i}>
                          {spreadLabel(shown, pageCount)}
                        </option>
                      ))}
                    </select>
                  )}
                </Field>
                <Button
                  title="Right or Page Down"
                  disabled={spread === spreads.length - 1}
                  onClick={() => turn(spread + 1)}
                >
                  Next
                </Button>
              </nav>
            </>
          )}
          <div className={styles.finish}>
            <FinishBook progress={progress} />
          </div>
        </div>
      </div>
      {!fullScreen.on && footer}
    </div>
  );
};

/** Zoomed pages that are wider than the window: there Left and Right scroll. */
const pansSideways = (target: Element): boolean => {
  const area = target.closest('[data-pan]');
  return area ? area.scrollWidth > area.clientWidth : false;
};

/** Page Up and Page Down anywhere on the page. Left and Right only while the book has the focus,
 *  because elsewhere they belong to the player. */
const usePageKeys = (back: () => void, forward: () => void): void => {
  const onKeyDown = useEffectEvent((event: KeyboardEvent) => {
    if (event.ctrlKey || event.metaKey || event.altKey || event.shiftKey) return;
    if (event.target instanceof HTMLSelectElement) return; // it has its own use for them
    const { key, target } = event;
    const arrows =
      target instanceof Element && target.closest('[data-own-arrows]') && !pansSideways(target);
    if (key === 'PageUp' || (arrows && key === 'ArrowLeft')) back();
    else if (key === 'PageDown' || (arrows && key === 'ArrowRight')) forward();
    else return;
    event.preventDefault(); // also keeps them from moving the position slider
  });
  useEffect(() => {
    window.addEventListener('keydown', onKeyDown);
    return () => window.removeEventListener('keydown', onKeyDown);
  }, []);
};

interface ZoomButtonsProps {
  zoom: number;
  onZoomChange: (zoom: number) => void;
}

/** No keys: - and + change the speed of the player. */
const ZoomButtons = ({ zoom, onZoomChange }: ZoomButtonsProps) => {
  const smaller = ZOOM_LEVELS.findLast((level) => level < zoom);
  const larger = ZOOM_LEVELS.find((level) => level > zoom);
  return (
    <div role="group" aria-label="Zoom" className={styles.zoom}>
      <IconButton
        label="Zoom out"
        disabled={smaller === undefined}
        onClick={() => smaller && onZoomChange(smaller)}
      >
        -
      </IconButton>
      <span role="status" className={styles.percent}>
        {zoom * 100}%
      </span>
      <IconButton
        label="Zoom in"
        disabled={larger === undefined}
        onClick={() => larger && onZoomChange(larger)}
      >
        +
      </IconButton>
    </div>
  );
};

interface FinishBookProps {
  progress: BookReaderProps['progress'];
}

const FinishBook = ({ progress }: FinishBookProps) => {
  const { done, busy, finish } = progress;
  const message = useRef<HTMLParagraphElement>(null);
  const pressed = useRef(false);
  // The button that was pressed is gone, so the focus moves to what replaced it.
  useEffect(() => {
    if (done && pressed.current) message.current?.focus();
  }, [done]);

  if (done) {
    return (
      <p ref={message} tabIndex={-1} className={styles.done}>
        <strong>
          <span aria-hidden="true">✓ </span>Finished.
        </strong>{' '}
        Marked Done in your Library.
      </p>
    );
  }
  return (
    <Button
      variant="primary"
      busy={busy}
      onClick={() => {
        pressed.current = true;
        finish();
      }}
    >
      Finish book
    </Button>
  );
};
