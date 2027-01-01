import { render, screen } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { useRef } from 'react';
import { afterEach, expect, it, vi } from 'vitest';
import { CardAnchor } from './CardAnchor';
import styles from './CardAnchor.module.css';
import { useOpenCard } from './useOpenCard';

const Text = () => {
  const openCard = useOpenCard();
  const triggerRef = useRef<HTMLSpanElement>(null);
  return (
    <div data-step-panel="">
      <p>
        <CardAnchor
          cardId="1"
          openCard={openCard}
          triggerRef={triggerRef}
          getTriggerClassName={() => undefined}
          triggerContent="word"
        >
          meaning <button type="button">save</button>
        </CardAnchor>
        <button type="button">next</button>
      </p>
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
    'font-size: 16px; --card-width-large: 18.75rem; --card-max-height: 17rem; --space-4: 1rem';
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

// jsdom does not lay out text, so this compares what is in it.
it('adds nothing to the text when a card opens', async () => {
  render(<Text />);
  const button = screen.getByRole('button', { name: 'word' });
  const text = button.closest('p');
  const closed = text?.querySelectorAll('*').length;
  await userEvent.hover(button);
  expect(text).not.toContainElement(screen.getByRole('status'));
  expect(text?.querySelectorAll('*')).toHaveLength(closed ?? 0);
});

it('stays open while the pointer is on the card', async () => {
  render(<Text />);
  await userEvent.hover(screen.getByRole('button', { name: 'word' }));
  await userEvent.hover(screen.getByRole('status'));
  expect(screen.getByRole('status')).toBeVisible();
  await userEvent.unhover(screen.getByRole('status'));
  expect(screen.queryByRole('status')).not.toBeInTheDocument();
});

it('goes with Tab from the word through its card to the next word, and back', async () => {
  render(<Text />);
  const focused = () => document.activeElement?.textContent;
  await userEvent.tab();
  expect(focused()).toBe('word');
  await userEvent.tab();
  expect(focused()).toBe('save');
  await userEvent.tab({ shift: true });
  expect(focused()).toBe('word');
  await userEvent.tab();
  await userEvent.tab();
  expect(focused()).toBe('next');
  expect(screen.queryByRole('status')).not.toBeInTheDocument();
});
