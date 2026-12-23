import { screen } from '@testing-library/react';
import { expect, it } from 'vitest';
import { App } from './App';
import { renderAt } from './test/helpers';

it('has links to the screens and a page for wrong addresses', () => {
  renderAt(<App />, '/nowhere');
  expect(screen.getByRole('heading', { name: 'Page not found' })).toBeVisible();
  expect(screen.getAllByRole('link').map((link) => link.textContent)).toEqual([
    'Japanese Daily Digest',
    'Today',
    'Library',
    'Words & Grammar',
    'Settings',
  ]);
});
