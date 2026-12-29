import { act, fireEvent, screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { beforeEach, expect, it, onTestFinished, vi } from 'vitest';
import type { BookLesson } from '../../api/types';
import { accept, instance, makeBook, renderAt } from '../../test/helpers';
import { LessonView } from './LessonView';
import { openPdf, type OpenPdf } from './pdfBook';

// jsdom has no canvas and no web worker, so pdf.js cannot run here.
vi.mock('./pdfBook', () => ({ openPdf: vi.fn() }));

const close = vi.fn();
const draw = vi.fn<OpenPdf['draw']>();

const pdfOpens = (opened: Promise<OpenPdf>) =>
  vi.mocked(openPdf).mockReturnValue({ opened, close });
const fourPages = () => Promise.resolve({ pageCount: 4, draw });

/** jsdom lays nothing out: every observed element gets the same room. */
class FakeResizeObserver implements ResizeObserver {
  constructor(private readonly onResize: ResizeObserverCallback) {}
  observe(target: Element) {
    const contentRect = {
      ...{ x: 0, y: 0, top: 0, left: 0, width: 1600, height: 800, right: 1600, bottom: 800 },
      toJSON: () => ({}),
    };
    const sizes = [{ inlineSize: 1600, blockSize: 800 }];
    const entry = {
      target,
      contentRect,
      borderBoxSize: sizes,
      contentBoxSize: sizes,
      devicePixelContentBoxSize: sizes,
    };
    this.onResize([entry], this);
  }
  unobserve() {}
  disconnect() {}
}

beforeEach(() => {
  vi.stubGlobal('ResizeObserver', FakeResizeObserver);
  close.mockReset();
  vi.mocked(openPdf).mockReset();
  draw.mockReset().mockImplementation((pages, room) =>
    Promise.resolve(
      pages.map(() => {
        const canvas = document.createElement('canvas');
        canvas.width = room.width;
        return canvas;
      }),
    ),
  );
  pdfOpens(fourPages());
});

const show = (lesson: BookLesson, url = '/') =>
  renderAt(<LessonView lesson={lesson} onLessonChange={vi.fn()} onRemakeStarted={vi.fn()} />, url);

const audio = () => instance(screen.getByTestId('audio'), HTMLAudioElement);

it('plays the narration first, then shows the PDF as it is', async () => {
  show(makeBook());
  expect(screen.getByRole('link', { name: 'Make another lesson' })).toBeVisible();
  await userEvent.click(screen.getByRole('button', { name: 'Show lesson details' }));
  expect(screen.getByText(/Tadoku Level 3 \(about N3\)/)).toBeVisible();
  expect(screen.getByText(/CC BY-NC-ND 4.0. Shown unmodified/)).toBeVisible();
  expect(audio()).toHaveAttribute('src', '/api/lessons/run1/book.mp3');
  expect(openPdf).not.toHaveBeenCalled();
  const narration = audio();

  await userEvent.click(screen.getByRole('button', { name: 'Next: Read' }));
  expect(await screen.findByRole('img', { name: 'Page 1 of 4' })).toBeVisible();
  expect(openPdf).toHaveBeenCalledWith('/api/lessons/run1/book.pdf');
  expect(screen.getByText(/CC BY-NC-ND 4.0. Shown unmodified/)).toBeVisible();
  expect(audio()).toBe(narration); // not restarted
});

it('has no step or tool that changes or explains the text', async () => {
  show(makeBook(), '/?step=read');
  await screen.findByRole('img', { name: 'Page 1 of 4' });
  expect(screen.queryByRole('button', { name: /Translate|Make audio/ })).toBeNull();
  expect(screen.queryByRole('switch', { name: 'Furigana' })).toBeNull();
  expect(screen.queryByRole('tab', { name: /Glossary/ })).toBeNull();
  expect(screen.queryByRole('radio')).toBeNull();
});

it('can be finished after reading', async () => {
  const stored = accept('put', '/lessons/run1/progress', { status: 'done', last_step: 'read' });
  show(makeBook(), '/?step=read');
  await userEvent.click(screen.getByRole('button', { name: 'Finish book' }));
  expect(await screen.findByText(/Marked Done in your Library/)).toHaveFocus();
  expect(screen.queryByRole('radio')).not.toBeInTheDocument();
  expect(stored).toEqual([{ step: 'read', finished: true }]);
});

const shown = (name: string) => screen.findByRole('img', { name });

it('turns two pages at a time, with buttons, keys and the page list', async () => {
  show(makeBook(), '/?step=read');
  const cover = await shown('Page 1 of 4');
  await waitFor(() => expect(cover.querySelectorAll('canvas')).toHaveLength(1));
  expect(screen.getByRole('button', { name: 'Previous' })).toBeDisabled();

  await userEvent.click(screen.getByRole('button', { name: 'Next' }));
  const pages = await shown('Pages 2-3 of 4');
  await waitFor(() => expect(pages.querySelectorAll('canvas')).toHaveLength(2));

  await userEvent.keyboard('{PageDown}');
  await shown('Page 4 of 4');
  expect(screen.getByRole('button', { name: 'Next' })).toBeDisabled();
  await userEvent.keyboard('{PageDown}'); // nothing after the last page
  await userEvent.keyboard('{PageUp}');
  await shown('Pages 2-3 of 4');

  await userEvent.selectOptions(screen.getByRole('combobox', { name: 'Go to page' }), [
    'Page 1 of 4',
  ]);
  await shown('Page 1 of 4');
});

it('keeps the page while listening, and closes the PDF', async () => {
  show(makeBook(), '/?step=read');
  await userEvent.click(await screen.findByRole('button', { name: 'Next' }));
  await userEvent.click(screen.getByRole('button', { name: '1. Listen' }));
  expect(close).toHaveBeenCalled();
  await userEvent.click(screen.getByRole('button', { name: '2. Read' }));
  await shown('Pages 2-3 of 4');
});

it('says when the book cannot be read, and tries again', async () => {
  pdfOpens(Promise.reject(new Error('Invalid PDF structure.')));
  show(makeBook(), '/?step=read');
  expect(await screen.findByRole('alert')).toHaveTextContent(
    'The book could not be opened: Invalid PDF structure.',
  );
  pdfOpens(fourPages());
  await userEvent.click(screen.getByRole('button', { name: 'Try again' }));
  await shown('Page 1 of 4');
});

it('says when a page cannot be drawn', async () => {
  draw.mockRejectedValue(new Error('broken image'));
  show(makeBook(), '/?step=read');
  expect(await screen.findByRole('alert')).toHaveTextContent(
    'Page 1 of 4 could not be shown: broken image',
  );
});

it('drops the error of a page when another is opened', async () => {
  draw.mockRejectedValueOnce(new Error('broken image'));
  draw.mockReturnValue(new Promise(() => {})); // the next pages are still being drawn
  show(makeBook(), '/?step=read');
  await screen.findByRole('alert');
  await userEvent.click(screen.getByRole('button', { name: 'Next' }));
  expect(screen.queryByRole('alert')).not.toBeInTheDocument();
});

it('keeps the middle of the page in the middle when zooming, and starts a new page at the top', async () => {
  show(makeBook(), '/?step=read');
  const pages = await shown('Page 1 of 4');
  await waitFor(() => expect(pages.querySelector('canvas')).toBeInTheDocument());
  const area = screen.getByRole('group', { name: 'Book pages' });
  // As wide as what was drawn, in a window of 1600.
  Object.defineProperties(area, {
    scrollWidth: { get: () => area.querySelector('canvas')?.width },
    clientWidth: { value: 1600 },
    scrollHeight: { value: 800 },
    clientHeight: { value: 800 },
    scrollLeft: { value: 0, writable: true },
  });
  await userEvent.click(screen.getByRole('button', { name: 'Zoom in' }));
  await waitFor(() => expect(area.scrollLeft).toBe(200));
  await userEvent.click(screen.getByRole('button', { name: 'Next' }));
  await waitFor(() => expect(area.scrollLeft).toBe(0));
});

it('zooms the pages, and keeps the zoom on the next ones', async () => {
  show(makeBook(), '/?step=read');
  await shown('Page 1 of 4');
  const size = () => draw.mock.lastCall?.[1];
  await waitFor(() => expect(size()).toEqual({ width: 1600, height: 800 }));
  expect(screen.getByRole('button', { name: 'Zoom out' })).toBeDisabled();

  await userEvent.click(screen.getByRole('button', { name: 'Zoom in' }));
  expect(screen.getByText('125%')).toBeVisible();
  await waitFor(() => expect(size()).toEqual({ width: 2000, height: 1000 }));
  await userEvent.click(screen.getByRole('button', { name: 'Next' }));
  await shown('Pages 2-3 of 4');
  await waitFor(() => expect(size()).toEqual({ width: 2000, height: 1000 }));

  for (let i = 0; i < 3; i++) {
    await userEvent.click(screen.getByRole('button', { name: 'Zoom in' }));
  }
  expect(screen.getByText('200%')).toBeVisible();
  expect(screen.getByRole('button', { name: 'Zoom in' })).toBeDisabled();
});

it('turns the pages with Left and Right once the book is clicked, and moves the narration elsewhere', async () => {
  show(makeBook(), '/?step=read');
  const cover = await shown('Page 1 of 4');
  fireEvent.loadedMetadata(
    Object.defineProperty(audio(), 'duration', { value: 60, configurable: true }),
  );
  await userEvent.click(cover);
  await userEvent.keyboard('{ArrowRight}');
  await shown('Pages 2-3 of 4');
  // The button is disabled on the last page, but the book keeps the focus.
  await userEvent.click(screen.getByRole('button', { name: 'Next' }));
  await shown('Page 4 of 4');
  await userEvent.keyboard('{ArrowLeft}');
  await shown('Pages 2-3 of 4');
  expect(audio().currentTime).toBe(0);

  await userEvent.click(screen.getByRole('button', { name: 'Show player' }));
  await userEvent.click(screen.getByRole('button', { name: 'Forward 10 seconds' }));
  await userEvent.keyboard('{ArrowRight}');
  expect(audio().currentTime).toBe(20);
  await shown('Pages 2-3 of 4');
});

it('scrolls wide pages with Left and Right instead of turning them', async () => {
  show(makeBook(), '/?step=read');
  await userEvent.click(await screen.findByRole('button', { name: 'Zoom in' }));
  const area = screen.getByRole('group', { name: 'Book pages' });
  Object.defineProperty(area, 'scrollWidth', { value: 2000 });
  Object.defineProperty(area, 'clientWidth', { value: 1600 });
  act(() => area.focus());
  await userEvent.keyboard('{ArrowRight}');
  await shown('Page 1 of 4');
});

it('shows the pages and their buttons on the full screen, and goes back', async () => {
  let element: Element | null = null;
  const change = (to: Element | null) => {
    element = to;
    document.dispatchEvent(new Event('fullscreenchange'));
    return Promise.resolve();
  };
  const define = (target: object, name: string, property: PropertyDescriptor) => {
    Object.defineProperty(target, name, { configurable: true, ...property });
    onTestFinished(() => void Reflect.deleteProperty(target, name));
  };
  define(document, 'fullscreenEnabled', { value: true });
  define(document, 'fullscreenElement', { get: () => element });
  define(document, 'exitFullscreen', { value: () => change(null) });
  define(HTMLElement.prototype, 'requestFullscreen', {
    value(this: HTMLElement) {
      return change(this);
    },
  });

  show(makeBook(), '/?step=read');
  const pages = await shown('Page 1 of 4');
  await userEvent.click(screen.getByRole('button', { name: 'Full screen' }));
  const full = instance(element, HTMLElement);
  expect(full).toContainElement(pages);
  expect(full).toContainElement(screen.getByRole('button', { name: 'Next' }));

  await userEvent.click(screen.getByRole('button', { name: 'Exit full screen' }));
  expect(element).toBeNull();
  expect(screen.getByRole('button', { name: 'Full screen' })).toBeVisible();

  await userEvent.click(screen.getByRole('button', { name: 'Full screen' }));
  act(() => void change(null)); // Escape
  expect(screen.getByRole('button', { name: 'Full screen' })).toBeVisible();
});

it('has no full screen button where the browser does not allow it', async () => {
  show(makeBook(), '/?step=read');
  await shown('Page 1 of 4');
  expect(screen.queryByRole('button', { name: 'Full screen' })).not.toBeInTheDocument();
});
