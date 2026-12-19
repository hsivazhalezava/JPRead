import { render, screen } from '@testing-library/react';
import { expect, it } from 'vitest';
import { Table } from './Table';

it('is a table with its rows', () => {
  render(
    <Table>
      <tbody>
        <tr>
          <th scope="row">Split</th>
          <td>code</td>
        </tr>
      </tbody>
    </Table>,
  );
  expect(screen.getByRole('table')).toBeVisible();
  expect(screen.getByRole('rowheader', { name: 'Split' })).toBeVisible();
});
