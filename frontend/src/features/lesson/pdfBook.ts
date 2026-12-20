import * as pdfjs from 'pdfjs-dist';
import type { PDFDocumentProxy, RenderTask } from 'pdfjs-dist';
import workerUrl from 'pdfjs-dist/build/pdf.worker.min.mjs?url';

// Loaded only when a book is opened (usePdf): it brings all of pdf.js with it.

pdfjs.GlobalWorkerOptions.workerSrc = workerUrl;

// Files that pdf.js asks for by name: character maps for Japanese fonts, fonts that are not in the
// PDF, and image decoders. Each is fetched only if a book needs it.
const dataFiles = import.meta.glob<string>(
  [
    '/node_modules/pdfjs-dist/cmaps/*.bcmap',
    '/node_modules/pdfjs-dist/standard_fonts/*.{pfb,ttf}',
    '/node_modules/pdfjs-dist/wasm/{jbig2,openjpeg}.wasm',
  ],
  { query: '?url&no-inline', import: 'default', eager: true },
);
const dataUrls = new Map(
  Object.entries(dataFiles).map(([path, url]) => [path.slice(path.lastIndexOf('/') + 1), url]),
);

/** In place of cMapUrl and the like, which need the files under their own names in one folder. */
class DataFiles {
  async fetch({ filename }: { filename: string }): Promise<Uint8Array> {
    const url = dataUrls.get(filename);
    if (!url) throw new Error(`pdf.js asked for an unknown file: ${filename}`);
    const response = await fetch(url);
    if (!response.ok) throw new Error(`${filename} could not be loaded (${response.status})`);
    return new Uint8Array(await response.arrayBuffer());
  }
}

export interface Size {
  width: number;
  height: number;
}

export interface OpenPdf {
  pageCount: number;
  draw: (pages: number[], room: Size, signal: AbortSignal) => Promise<HTMLCanvasElement[] | null>;
}

export interface PdfTask {
  opened: Promise<OpenPdf>;
  /** Also while it is still opening. */
  close: () => void;
}

export const openPdf = (url: string): PdfTask => {
  const task = pdfjs.getDocument({ url, BinaryDataFactory: DataFiles });
  return {
    opened: task.promise.then((file) => ({
      pageCount: file.numPages,
      draw: (pages, room, signal) => drawPages(file, pages, room, signal),
    })),
    close: () => void task.destroy(),
  };
};

/** Draws pages side by side, as large as fits. Null if the signal was aborted. */
const drawPages = async (
  pdf: PDFDocumentProxy,
  numbers: number[],
  room: Size,
  signal: AbortSignal,
): Promise<HTMLCanvasElement[] | null> => {
  const pages = await Promise.all(numbers.map((n) => pdf.getPage(n)));
  if (signal.aborted) return null;

  const sizes = pages.map((page) => page.getViewport({ scale: 1 }));
  const fit = Math.min(
    room.width / sizes.reduce((sum, { width }) => sum + width, 0),
    room.height / Math.max(...sizes.map(({ height }) => height)),
  );
  const density = window.devicePixelRatio;

  const tasks: RenderTask[] = [];
  const canvases = pages.map((page) => {
    const viewport = page.getViewport({ scale: fit * density });
    const canvas = document.createElement('canvas');
    canvas.width = Math.floor(viewport.width);
    canvas.height = Math.floor(viewport.height);
    canvas.style.width = `${canvas.width / density}px`;
    canvas.style.height = `${canvas.height / density}px`;
    tasks.push(page.render({ canvas, viewport }));
    return canvas;
  });
  const cancel = () => tasks.forEach((task) => task.cancel());
  signal.addEventListener('abort', cancel);
  try {
    await Promise.all(tasks.map((task) => task.promise));
  } catch (error) {
    if (signal.aborted) return null; // a cancelled page rejects
    throw error;
  } finally {
    signal.removeEventListener('abort', cancel);
  }
  return signal.aborted ? null : canvases;
};
