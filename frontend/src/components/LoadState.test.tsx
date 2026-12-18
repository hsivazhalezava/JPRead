import { render, screen } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { expect, it, vi } from 'vitest';
import { LoadState } from './LoadState';

it('shows loading, then an error with a retry', async () => {
  const onRetry = vi.fn();
  const { rerender } = render(<LoadState error={null} onRetry={onRetry} />);
  expect(screen.getByRole('status')).toHaveTextContent('Loading');
  rerender(<LoadState error="No lesson." onRetry={onRetry} />);
  expect(screen.getByRole('alert')).toHaveTextContent('No lesson.');
  await userEvent.click(screen.getByRole('button', { name: 'Try again' }));
  expect(onRetry).toHaveBeenCalledOnce();
});
