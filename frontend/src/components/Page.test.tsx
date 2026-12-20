import { render, screen } from '@testing-library/react';
import { expect, it } from 'vitest';
import { Page } from './Page';

it('shows its content', () => {
  render(<Page wide>Words</Page>);
  expect(screen.getByText('Words')).toBeVisible();
});
