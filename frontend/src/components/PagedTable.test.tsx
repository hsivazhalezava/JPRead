import { render, screen } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { expect, it } from 'vitest';
import { PagedTable } from './PagedTable';

it('shows one page of the rows under its columns', async () => {
  const columns = [{ columnName: 'Word' }, { ariaColumnName: 'Actions' }];
  render(
    <PagedTable
      columns={columns}
      items={['a', 'b', 'c']}
      pageSize={2}
      pagerLabel="Word pages"
      noun="words"
    >
      {(word) => (
        <tr key={word}>
          <th scope="row">{word}</th>
          <td />
        </tr>
      )}
    </PagedTable>,
  );
  const rows = () => screen.getAllByRole('rowheader').map((cell) => cell.textContent);
  expect(screen.getByRole('columnheader', { name: 'Word' })).toBeVisible();
  expect(screen.getByRole('columnheader', { name: 'Actions' })).toBeEmptyDOMElement();
  expect(rows()).toEqual(['a', 'b']);
  await userEvent.click(screen.getByRole('button', { name: 'Next' }));
  expect(rows()).toEqual(['c']);
});
