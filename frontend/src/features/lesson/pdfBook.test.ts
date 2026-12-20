import { beforeEach, expect, it, vi } from 'vitest';
import { openPdf } from './pdfBook';

interface Params {
  BinaryDataFactory: new () => { fetch: (file: { filename: string }) => Promise<Uint8Array> };
}

const getDocument = vi.hoisted(() => vi.fn<(params: Params) => object>());

// jsdom has no canvas and no web worker: pdf.js itself is faked.
vi.mock('pdfjs-dist', () => ({ getDocument, GlobalWorkerOptions: {} }));

const cancel = vi.fn();
const destroy = vi.fn();
const signal = () => new AbortController().signal;

/** A document whose pages are 100 by 200, drawn as `render` says. */
const opens = (render: () => Promise<void> = () => Promise.resolve()) => {
  const page = {
    getViewport: ({ scale }: { scale: number }) => ({ width: 100 * scale, height: 200 * scale }),
    render: () => ({ promise: render(), cancel }),
  };
  getDocument.mockReturnValue({
    promise: Promise.resolve({ numPages: 3, getPage: () => Promise.resolve(page) }),
    destroy,
  });
  return openPdf('/book.pdf');
};

beforeEach(() => {
  getDocument.mockReset();
  cancel.mockReset();
  destroy.mockReset();
  vi.unstubAllGlobals();
});

it('says how many pages there are, and can be closed', async () => {
  const task = opens();
  expect((await task.opened).pageCount).toBe(3);
  task.close();
  expect(destroy).toHaveBeenCalled();
});

it('draws pages side by side as large as both sides of the room allow', async () => {
  const pdf = await opens().opened;
  const sizesIn = async (width: number, height: number) => {
    const canvases = await pdf.draw([2, 3], { width, height }, signal());
    return canvases?.map((canvas) => [canvas.style.width, canvas.style.height]);
  };
  const narrow = ['200px', '400px'];
  expect(await sizesIn(400, 600)).toEqual([narrow, narrow]); // the width limits
  const low = ['150px', '300px'];
  expect(await sizesIn(1000, 300)).toEqual([low, low]); // the height limits
});

it('stops drawing when aborted', async () => {
  let reject: ((reason: Error) => void) | undefined;
  const pdf = await opens(() => new Promise((_, no) => (reject = no))).opened;
  const abort = new AbortController();
  const drawn = pdf.draw([1], { width: 100, height: 200 }, abort.signal);
  await vi.waitFor(() => expect(reject).toBeDefined());
  abort.abort();
  expect(cancel).toHaveBeenCalled();
  reject?.(new Error('cancelled'));
  expect(await drawn).toBeNull();
});

it('passes on a page that cannot be drawn', async () => {
  const pdf = await opens(() => Promise.reject(new Error('broken image'))).opened;
  await expect(pdf.draw([1], { width: 100, height: 200 }, signal())).rejects.toThrow(
    'broken image',
  );
});

it('says which data file pdf.js could not have', async () => {
  opens();
  const params = getDocument.mock.lastCall?.[0];
  if (!params) throw new Error('no document was asked for');
  const files = new params.BinaryDataFactory();
  await expect(files.fetch({ filename: 'nothing.bcmap' })).rejects.toThrow(
    'pdf.js asked for an unknown file: nothing.bcmap',
  );
  vi.stubGlobal('fetch', () => Promise.resolve(new Response(null, { status: 404 })));
  await expect(files.fetch({ filename: 'UniJIS-UTF16-H.bcmap' })).rejects.toThrow(
    'UniJIS-UTF16-H.bcmap could not be loaded (404)',
  );
});
