import { act, screen } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { afterEach, expect, it } from 'vitest';
import indexHtml from '../../index.html?raw';
import '../styles/base.css';
import { renderAt, setSystemTheme } from '../test/helpers';
import { AppHeader } from './AppHeader';

/** What the CSS makes of the choice: 'light dark' leaves it to the system. */
const colorScheme = () => getComputedStyle(document.documentElement).colorScheme;
const forgetPage = () => delete document.documentElement.dataset.theme;

/** Runs the script in index.html, which applies the stored theme. */
const loadPage = () => {
  const page = new DOMParser().parseFromString(indexHtml, 'text/html');
  const script = document.createElement('script'); // a parsed one does not run
  script.textContent = page.querySelector('script:not([src])')?.textContent ?? '';
  document.head.append(script);
  script.remove();
};

afterEach(forgetPage);

it('marks the link of the open screen', () => {
  renderAt(<AppHeader />, '/words');
  expect(screen.getByRole('link', { current: 'page' })).toHaveTextContent('Words & Grammar');
});

it('links the name of the app to Today', () => {
  renderAt(<AppHeader />, '/words');
  expect(screen.getByRole('link', { name: 'Japanese Daily Digest' })).toHaveAttribute('href', '/');
});

it('follows the system until the theme is switched', async () => {
  setSystemTheme('dark');
  const { unmount } = renderAt(<AppHeader />, '/');
  expect(colorScheme()).toBe('light dark');

  await userEvent.click(screen.getByRole('button', { name: 'Light theme' }));
  expect(colorScheme()).toBe('light');

  unmount();
  forgetPage();
  loadPage();
  renderAt(<AppHeader />, '/');
  expect(screen.getByRole('button', { name: 'Dark theme' })).toBeVisible();
  expect(colorScheme()).toBe('light');

  await userEvent.click(screen.getByRole('button', { name: 'Dark theme' }));
  expect(colorScheme()).toBe('light dark');
  act(() => setSystemTheme('light'));
  expect(screen.getByRole('button', { name: 'Dark theme' })).toBeVisible();
});
