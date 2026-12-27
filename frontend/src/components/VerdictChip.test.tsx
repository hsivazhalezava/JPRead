import { render, screen } from '@testing-library/react';
import { expect, it } from 'vitest';
import { reportVerdict, VerdictChip } from './VerdictChip';

it('says the result of a check in words', () => {
  const { rerender } = render(<VerdictChip verdict={reportVerdict({ passed: false })} />);
  expect(screen.getByText('✗ Failed')).toBeVisible();
  rerender(<VerdictChip verdict={reportVerdict(null)} />);
  expect(screen.getByText('– Not checked')).toBeVisible();
});
