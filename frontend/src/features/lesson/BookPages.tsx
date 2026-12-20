import { useEffect, useRef, useState } from 'react';
import { errorText } from '../../api/client';
import { ErrorText } from '../../components/ErrorText';
import styles from './BookReader.module.css';
import type { OpenPdf, Size } from './pdfBook';

const scrollToStart = (scroller: HTMLElement) => {
  scroller.scrollTop = 0;
  scroller.scrollLeft = 0;
};

/** Remembers what is in the middle, and returns how to bring it back there at the new size. */
const keepCentre = (before: HTMLElement) => {
  const x = (before.scrollLeft + before.clientWidth / 2) / before.scrollWidth;
  const y = (before.scrollTop + before.clientHeight / 2) / before.scrollHeight;
  return (scroller: HTMLElement) => {
    scroller.scrollLeft = x * scroller.scrollWidth - scroller.clientWidth / 2;
    scroller.scrollTop = y * scroller.scrollHeight - scroller.clientHeight / 2;
  };
};

interface DrawError {
  /** The pages that could not be drawn. */
  pages: number[];
  message: string;
}

interface BookPagesProps {
  pdf: OpenPdf;
  pages: number[];
  label: string;
  /** 1 fits the space there is. Larger pages scroll. */
  zoom: number;
}

/** Pages as published, drawn to fit the space there is, or larger. */
export const BookPages = ({ pdf, pages, label, zoom }: BookPagesProps) => {
  const space = useRef<HTMLDivElement>(null);
  const scroller = useRef<HTMLDivElement>(null);
  const box = useRef<HTMLDivElement>(null);
  const drawn = useRef<number[] | null>(null);
  const [room, setRoom] = useState<Size | null>(null);
  const [failed, setFailed] = useState<DrawError | null>(null);
  // Not the error of the pages that were open before.
  const error = failed?.pages === pages ? failed.message : null;

  useEffect(() => {
    const observer = new ResizeObserver(([entry]) => {
      if (!entry) return;
      const { width, height } = entry.contentRect;
      setRoom({ width, height });
    });
    // Not the scroller: its scrollbars would change the size, and the size the scrollbars.
    if (space.current) observer.observe(space.current);
    return () => observer.disconnect();
  }, []);

  useEffect(() => {
    if (!room?.width || !room.height) return;
    const abort = new AbortController();
    const size = { width: room.width * zoom, height: room.height * zoom };
    pdf.draw(pages, size, abort.signal).then(
      (canvases) => {
        if (!canvases || !scroller.current) return;
        setFailed(null);
        const restore = drawn.current === pages ? keepCentre(scroller.current) : scrollToStart;
        box.current?.replaceChildren(...canvases); // the old pages stay until now, so no flicker
        drawn.current = pages;
        restore(scroller.current);
      },
      (reason: unknown) => {
        if (abort.signal.aborted) return;
        box.current?.replaceChildren();
        setFailed({ pages, message: errorText(reason) });
      },
    );
    return () => abort.abort();
  }, [pdf, pages, room, zoom]);

  return (
    <>
      <ErrorText error={error && `${label} could not be shown: ${error}`} />
      <div ref={space} className={styles.space}>
        {/* Focusable while there is something to scroll, for the arrow keys. */}
        <div
          ref={scroller}
          role="group"
          aria-label="Book pages"
          tabIndex={zoom > 1 ? 0 : undefined}
          data-pan=""
          className={styles.scroller}
        >
          <div ref={box} role="img" aria-label={label} className={styles.pages} />
        </div>
      </div>
    </>
  );
};
