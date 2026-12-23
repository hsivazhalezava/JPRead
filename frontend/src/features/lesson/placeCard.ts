export interface CardSize {
  width: number;
  height: number;
}

type Box = Pick<DOMRect, 'left' | 'top' | 'bottom' | 'right'>;

export interface CardPlace {
  /** Over the word, where the player bar is too near under it. */
  above: boolean;
  /** Its right edge is at the end of the word, so that it goes to the left. */
  alignRight: boolean;
}

/** A token that is given in rem, in px. */
const remToken = (name: string): number => {
  const root = getComputedStyle(document.documentElement);
  return parseFloat(root.getPropertyValue(name)) * parseFloat(root.fontSize);
};

/**
 * The largest a card gets, with the gap to its word. Known before there is a card, and a card can
 * still grow to it when its meaning has loaded.
 */
export const cardSize = (): CardSize => {
  return {
    width: remToken('--card-width-large'),
    height: remToken('--card-max-height-large') + remToken('--space-4'),
  };
};

/** Where the card of a word fits inside the panel that scrolls. */
export const placeCard = (word: Box, panel: Box, card: CardSize): CardPlace => {
  const below = panel.bottom - word.bottom;
  return {
    above: below < card.height && word.top - panel.top > below,
    alignRight: word.left + card.width > panel.right,
  };
};
