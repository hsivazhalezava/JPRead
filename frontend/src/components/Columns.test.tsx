import { render, screen } from '@testing-library/react';
import { expect, it } from 'vitest';
import { Columns } from './Columns';

it('puts the texts side by side', () => {
  render(
    <Columns>
      <p>Original</p>
      <p>Final</p>
    </Columns>,
  );
  expect(screen.getByText('Original').parentElement).toHaveStyle({ display: 'grid' });
  expect(screen.getByText('Final')).toBeVisible();
});
