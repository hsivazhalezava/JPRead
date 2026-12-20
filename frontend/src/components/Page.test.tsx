import { render, screen } from '@testing-library/react';
import { expect, it } from 'vitest';
import { Page } from './Page';
import styles from './Page.module.css';

it('is wider only when asked', () => {
  const { rerender } = render(<Page>Words</Page>);
  expect(screen.getByText('Words')).not.toHaveClass(String(styles.wide));
  rerender(<Page wide>Words</Page>);
  expect(screen.getByText('Words')).toHaveClass(String(styles.wide));
});
