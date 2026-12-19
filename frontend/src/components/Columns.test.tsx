import { render, screen } from '@testing-library/react';
import { expect, it } from 'vitest';
import { Columns } from './Columns';

it('shows both texts', () => {
  render(
    <Columns>
      <p>Original</p>
      <p>Final</p>
    </Columns>,
  );
  expect(screen.getByText('Original')).toBeVisible();
  expect(screen.getByText('Final')).toBeVisible();
});
