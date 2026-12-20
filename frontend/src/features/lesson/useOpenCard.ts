import { useEffect, useState } from 'react';

interface OpenCard {
  key: string;
  pinned: boolean;
}

export interface OpenCardState {
  openKey: string | null;
  /** The card stays open when the pointer or the focus leaves the word. */
  pinned: boolean;
  /** Show the card only while the pointer or the focus is on the word. */
  hover: (key: string, inside: boolean) => void;
  /** Keep the card open, or close a kept one. */
  toggle: (key: string) => void;
  close: () => void;
}

/** Which word card is open. Escape or a click outside closes it. */
export const useOpenCard = (): OpenCardState => {
  const [card, setCard] = useState<OpenCard | null>(null);

  useEffect(() => {
    const onKeyDown = (event: KeyboardEvent) => {
      if (event.key === 'Escape') setCard(null);
    };
    const onPointerDown = (event: PointerEvent) => {
      const inside = event.target instanceof Element && event.target.closest('[data-word-open]');
      if (!inside) setCard(null);
    };
    window.addEventListener('keydown', onKeyDown);
    window.addEventListener('pointerdown', onPointerDown);
    return () => {
      window.removeEventListener('keydown', onKeyDown);
      window.removeEventListener('pointerdown', onPointerDown);
    };
  }, []);

  return {
    openKey: card?.key ?? null,
    pinned: card?.pinned ?? false,
    hover: (key, inside) =>
      setCard((old) => {
        if (old?.pinned) return old;
        if (inside) return { key, pinned: false };
        return old?.key === key ? null : old; // another word may be open by now
      }),
    toggle: (key) =>
      setCard((old) => (old?.key === key && old.pinned ? null : { key, pinned: true })),
    close: () => setCard(null),
  };
};
