import { render, screen } from '@testing-library/react';
import { expect, it } from 'vitest';
import { Chip } from './Chip';

it('shows its text', () => {
  render(<Chip tone="warn">Harder than requested</Chip>);
  expect(screen.getByText('Harder than requested')).toBeVisible();
});
