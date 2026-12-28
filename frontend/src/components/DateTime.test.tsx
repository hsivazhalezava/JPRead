import { render, screen } from '@testing-library/react';
import { expect, it } from 'vitest';
import { formatDateTime } from '../utils/format';
import { DateTime } from './DateTime';

it('shows the moment, and has it in a form for machines', () => {
  const iso = '2026-12-19T08:00:00Z';
  render(<DateTime iso={iso} />);
  expect(screen.getByText(formatDateTime(iso))).toHaveAttribute('datetime', iso);
});
