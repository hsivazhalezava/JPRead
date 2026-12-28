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
import { useFocusWhenDone } from './useFocusWhenDone';
import { useFullScreen } from './useFullScreen';
import type { LessonProgress } from './useLessonProgress';
import { usePdf } from './usePdf';
import { ZOOM_LEVELS } from './zoom';

interface BookReaderProps {
  lesson: BookLesson;
  progress: Pick<LessonProgress, 'done' | 'finish' | 'busy'>;
  /** Index of the open spread: two facing pages, or the cover alone. */
  spread: number;
  onSpreadChange: (spread: number) => void;
  /** One of ZOOM_LEVELS. */
  zoom: number;
  onZoomChange: (zoom: number) => void;
  frame: StepPanelFrame;
}

/** Shows the PDF of a book as published two pages at a time. */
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
    // At the first and last spread the pressed button is disabled, and the focus would be lost.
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

/** Whether the target is in zoomed pages that scroll sideways. Left and Right scroll them then. */
const pansSideways = (target: Element): boolean => {
  const area = target.closest('[data-pan]');
  return area ? area.scrollWidth > area.clientWidth : false;
};

/** Page Up and Page Down always turn the pages. Left and Right do so only while the focus is in the
 *  book, because the player uses them everywhere else. */
const usePageKeys = (back: () => void, forward: () => void): void => {
  const onKeyDown = useEffectEvent((event: KeyboardEvent) => {
    if (event.ctrlKey || event.metaKey || event.altKey || event.shiftKey) return;
    if (event.target instanceof HTMLSelectElement) return; // these keys change its value
    const { key, target } = event;
    const arrows =
      target instanceof Element && target.closest('[data-own-arrows]') && !pansSideways(target);
    if (key === 'PageUp' || (arrows && key === 'ArrowLeft')) back();
    else if (key === 'PageDown' || (arrows && key === 'ArrowRight')) forward();
    else return;
    event.preventDefault(); // or a focused position slider would move too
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

/** No keyboard shortcuts, because - and + change the speed of the player. */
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
  const { done, busy } = progress;
  const { target, finish } = useFocusWhenDone<HTMLParagraphElement>(progress);

  if (done) {
    return (
      <p ref={target} tabIndex={-1} className={styles.done}>
        <strong>
          <span aria-hidden="true">✓ </span>Finished.
        </strong>{' '}
        Marked Done in your Library.
      </p>
    );
  }
  return (
    <Button variant="primary" busy={busy} onClick={finish}>
      Finish book
    </Button>
  );
};
