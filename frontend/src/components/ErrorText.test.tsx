import { render, screen } from '@testing-library/react';
import { expect, it } from 'vitest';
import { ErrorText } from './ErrorText';

it('shows an error, and nothing without one', () => {
  const { container, rerender } = render(<ErrorText error="Outage" />);
  expect(screen.getByRole('alert')).toHaveTextContent('Outage');
  rerender(<ErrorText error={null} />);
  expect(container).toBeEmptyDOMElement();
});
