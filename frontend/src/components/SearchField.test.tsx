import { render, screen } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { expect, it, vi } from 'vitest';
import { SearchField } from './SearchField';

it('reports what is typed', async () => {
  const onChange = vi.fn();
  render(<SearchField label="Search" placeholder="Word" value="" onChange={onChange} />);
  await userEvent.type(screen.getByRole('searchbox', { name: 'Search' }), '駅');
  expect(onChange).toHaveBeenCalledExactlyOnceWith('駅');
});
