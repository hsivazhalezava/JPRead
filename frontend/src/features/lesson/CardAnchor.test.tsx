import { render, screen } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { useRef } from 'react';
import { afterEach, expect, it, vi } from 'vitest';
import { CardAnchor } from './CardAnchor';
import styles from './CardAnchor.module.css';
import { useOpenCard } from './useOpenCard';

interface TextProps {
  breakAfter?: boolean;
}

const Text = ({ breakAfter = false }: TextProps) => {
  const card = useOpenCard();
  const button = useRef<HTMLSpanElement>(null);
  return (
    <div data-step-panel="">
      <CardAnchor
        cardKey="1"
        card={card}
        button={button}
        className={() => undefined}
        trigger="word"
        breakAfter={breakAfter}
      >
        meaning
      </CardAnchor>
    </div>
  );
};

afterEach(() => {
  vi.restoreAllMocks();
  document.documentElement.removeAttribute('style');
});

it('knows where the card goes before it draws it', async () => {
  // jsdom loads no tokens and lays nothing out: a word at the right end of a panel.
  document.documentElement.style.cssText =
    'font-size: 16px; --card-width-large: 18.75rem; --card-max-height-large: 17rem; --space-4: 1rem';
  const drawnWhenMeasured: boolean[] = [];
  vi.spyOn(Element.prototype, 'getBoundingClientRect').mockImplementation(function (this: Element) {
    drawnWhenMeasured.push(screen.queryByRole('status') !== null);
    const panel = this.hasAttribute('data-step-panel');
    return new DOMRect(panel ? 0 : 950, 0, panel ? 1000 : 40, panel ? 800 : 30);
  });
  render(<Text />);

  await userEvent.hover(screen.getByRole('button', { name: 'word' }));

  expect(screen.getByRole('status')).toHaveClass(String(styles.alignRight));
  expect(drawnWhenMeasured).toEqual([false, false]);
});

// The fix itself is CSS for Firefox, which jsdom does not lay out.
it('puts a line break after an open word only if a line could break there', async () => {
  const { container, rerender } = render(<Text />);
  await userEvent.hover(screen.getByRole('button', { name: 'word' }));
  const lineBreak = () => container.querySelector(`.${String(styles.lineBreak)}`);
  expect(lineBreak()).toBeNull();
  rerender(<Text breakAfter />);
  expect(lineBreak()).toBeInTheDocument();
  await userEvent.unhover(screen.getByRole('button', { name: 'word' }));
  expect(lineBreak()).toBeNull();
});
