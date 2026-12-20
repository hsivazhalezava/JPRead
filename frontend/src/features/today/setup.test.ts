import { expect, it } from 'vitest';
import { makeStatus } from '../../test/helpers';
import { itemState } from './setup';

it('takes the first missing item as the one being downloaded', () => {
  const { setup } = makeStatus();
  const running = { ...setup, state: 'running', missing: ['jmdict', 'scp', 'word_list'] } as const;
  const states = (['wikinews', 'jmdict', 'scp', 'word_list'] as const).map((item) =>
    itemState({ ...running, missing: [...running.missing] }, item),
  );
  expect(states).toEqual(['ready', 'downloading', 'waiting', 'missing']);
});
