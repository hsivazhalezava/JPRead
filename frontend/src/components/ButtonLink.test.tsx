import { screen } from '@testing-library/react';
import { expect, it } from 'vitest';
import { renderAt } from '../test/helpers';
import { ButtonLink } from './ButtonLink';

it('is a link', () => {
  renderAt(<ButtonLink to="/library">Open Library</ButtonLink>);
  expect(screen.getByRole('link', { name: 'Open Library' })).toHaveAttribute('href', '/library');
});
