import { render, screen } from '@testing-library/react';
import { expect, it } from 'vitest';
import { PageHeader } from './PageHeader';

it('shows the title with its note and buttons', () => {
  render(
    <PageHeader title="Words" note="2 saved words">
      <button>Export</button>
    </PageHeader>,
  );
  expect(screen.getByRole('heading', { level: 1 })).toHaveTextContent('Words');
  expect(screen.getByText('2 saved words')).toBeVisible();
  expect(screen.getByRole('button', { name: 'Export' })).toBeVisible();
});
