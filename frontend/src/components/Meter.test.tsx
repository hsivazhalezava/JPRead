import { render } from '@testing-library/react';
import { expect, it } from 'vitest';
import { Meter } from './Meter';

it('is filled by the share', () => {
  const { container } = render(<Meter value={16} max={20} />);
  expect(container.querySelector('progress')?.position).toBe(0.8);
});
