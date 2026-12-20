import { render, screen } from '@testing-library/react';
import { expect, it } from 'vitest';
import { StepIcon } from './StepIcon';

it('shows a sign for the state, hidden from screen readers', () => {
  render(<StepIcon state="stopped" />);
  expect(screen.getByText('✗')).toHaveAttribute('aria-hidden', 'true');
});
