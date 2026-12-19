import { render, screen } from '@testing-library/react';
import { expect, it } from 'vitest';
import { Card } from './Card';

it('is a region if it has a name', () => {
  render(<Card aria-label="Player">Play</Card>);
  expect(screen.getByRole('region', { name: 'Player' })).toHaveTextContent('Play');
});
