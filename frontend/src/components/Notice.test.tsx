import { render, screen } from '@testing-library/react';
import { expect, it } from 'vitest';
import { Notice } from './Notice';

it('is announced only if it has a role', () => {
  const { rerender } = render(<Notice>No words yet.</Notice>);
  expect(screen.getByText('No words yet.')).toBeVisible();
  expect(screen.queryByRole('alert')).not.toBeInTheDocument();
  rerender(
    <Notice tone="bad" role="alert">
      Outage
    </Notice>,
  );
  expect(screen.getByRole('alert')).toHaveTextContent('Outage');
});
