// The largest size of a card, as in CardAnchor.module.css, in px.
const WIDTH = 300;
const HEIGHT = 300;

type Box = Pick<DOMRect, 'left' | 'top' | 'bottom' | 'right'>;

export interface CardPlace {
  /** Over the word, where the player bar is too near under it. */
  above: boolean;
  /** Its right edge is at the end of the word, so that it goes to the left. */
  alignRight: boolean;
}

/** Where the card of a word fits inside the panel that scrolls. */
export const placeCard = (word: Box, panel: Box): CardPlace => {
  const below = panel.bottom - word.bottom;
  return {
    above: below < HEIGHT && word.top - panel.top > below,
    alignRight: word.left + WIDTH > panel.right,
  };
};
