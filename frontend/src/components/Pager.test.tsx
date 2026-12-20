import { render, screen } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { expect, it, vi } from 'vitest';
import { Pager } from './Pager';
import { pageNumbers, pageOf } from './pages';

it('says what is shown and goes to another page', async () => {
  const onPageChange = vi.fn();
  const props = { label: 'Word pages', noun: 'words', size: 11, onPageChange };
  const { container, rerender } = render(<Pager {...props} total={30} page={0} />);
  expect(screen.getByRole('status')).toHaveTextContent('1-11 of 30 words');
  expect(screen.getByRole('button', { name: 'Previous' })).toBeDisabled();
  await userEvent.click(screen.getByRole('button', { name: 'Page 3' }));
  expect(onPageChange).toHaveBeenLastCalledWith(2);

  rerender(<Pager {...props} total={30} page={2} />);
  expect(screen.getByRole('status')).toHaveTextContent('23-30 of 30 words');
  expect(screen.getByRole('button', { current: 'page' })).toHaveTextContent('3');
  expect(screen.getByRole('button', { name: 'Next' })).toBeDisabled();

  rerender(<Pager {...props} total={11} page={0} />);
  expect(container).toBeEmptyDOMElement();
});

it('shows the last page when the open one is gone', () => {
  expect(pageOf([1, 2, 3], 1, 2)).toEqual({ rows: [3], page: 1 });
  expect(pageOf([1, 2], 1, 2)).toEqual({ rows: [1, 2], page: 0 });
  expect(pageOf([], 0, 2)).toEqual({ rows: [], page: 0 });
});

it('leaves out page numbers when there are many', () => {
  expect(pageNumbers(1, 3)).toEqual([0, 1, 2]);
  expect(pageNumbers(0, 40)).toEqual([0, 1, null, 39]);
  expect(pageNumbers(20, 40)).toEqual([0, null, 19, 20, 21, null, 39]);
});
