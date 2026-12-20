import { render, screen } from '@testing-library/react';
import { expect, it } from 'vitest';
import { EmptyState } from './EmptyState';

it('does not read out the picture', () => {
  render(
    <EmptyState title="No lessons yet" preview={<h3>Example</h3>}>
      <p>Make one on Today.</p>
    </EmptyState>,
  );
  expect(screen.getByRole('heading', { name: 'No lessons yet' })).toBeVisible();
  expect(screen.getByText('Make one on Today.')).toBeVisible();
  expect(screen.queryByRole('heading', { name: 'Example' })).not.toBeInTheDocument();
});
