export interface CardSize {
  width: number;
  height: number;
}

type Box = Pick<DOMRect, 'left' | 'top' | 'bottom' | 'right'>;

export interface CardPlacement {
  /** Over the word, where the player bar is too near under it. It can cover what is above the panel,
   *  but should not cover the player. */
  above: boolean;
  /** Its right edge is at the end of the word, so that it goes to the left. For words in the right
   *  half, and where it would not fit. */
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
    height: remToken('--card-max-height') + remToken('--space-4'),
  };
};

/** The best side for the card of a word. The boxes are measured from the top left of the window. */
export const placeCard = (word: Box, panel: Omit<Box, 'top'>, card: CardSize): CardPlacement => {
  const below = panel.bottom - word.bottom;
  const inRightHalf = word.left + word.right > panel.left + panel.right;
  return {
    above: below < card.height && word.top > below,
    alignRight: inRightHalf || word.left + card.width > panel.right,
  };
};
