import { useEffect, useState } from 'react';
import { errorText } from '../../api/client';
import type { OpenPdf, PdfTask } from './pdfBook';

interface Loading {
  status: 'loading';
}

interface Open {
  status: 'open';
  pdf: OpenPdf;
}

interface Failed {
  status: 'failed';
  error: string;
}

type Opened = Loading | Open | Failed;

type PdfState = Opened & {
  /** Open it again after an error. */
  retry: () => void;
};

const LOADING: Opened = { status: 'loading' };

export const usePdf = (url: string): PdfState => {
  const [attempt, setAttempt] = useState(0);
  const [opened, setOpened] = useState<Opened>(LOADING);

  useEffect(() => {
    let closed = false;
    let task: PdfTask | undefined;
    const open = async () => {
      try {
        const { openPdf } = await import('./pdfBook');
        if (closed) return;
        task = openPdf(url);
        const pdf = await task.opened;
        if (!closed) setOpened({ status: 'open', pdf });
      } catch (error) {
        if (!closed) setOpened({ status: 'failed', error: errorText(error) });
      }
    };
    void open();
    return () => {
      closed = true;
      task?.close();
    };
  }, [url, attempt]);

  return {
    ...opened,
    retry: () => {
      setOpened(LOADING);
      setAttempt((n) => n + 1);
    },
  };
};
