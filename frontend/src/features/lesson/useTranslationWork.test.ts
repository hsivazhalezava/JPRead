import { renderHook } from '@testing-library/react';
import { expect, it } from 'vitest';
import { useTranslationWork } from './useTranslationWork';

it.each(['{', '[]', '{"answers": 1}'])('starts empty when the stored value is %s', (stored) => {
  localStorage.setItem('translations:run1', stored);
  const { result } = renderHook(() => useTranslationWork('run1'));
  expect(result.current[0]).toEqual({ answers: {}, revealed: [] });
});
