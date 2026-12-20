import { render, screen } from '@testing-library/react';
import { expect, it } from 'vitest';
import { Chip } from './Chip';
import styles from './Chip.module.css';

it('shows its text in the colour of its tone', () => {
  render(<Chip tone="warn">Harder than requested</Chip>);
  expect(screen.getByText('Harder than requested')).toHaveClass(String(styles.warn));
});
