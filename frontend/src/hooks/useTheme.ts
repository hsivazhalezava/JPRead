import { useEffect, useState, useSyncExternalStore } from 'react';

export type Theme = 'light' | 'dark';

const KEY = 'theme'; // also read in index.html

const systemDark = () => window.matchMedia('(prefers-color-scheme: dark)');

const onSystemChange = (notify: () => void) => {
  const query = systemDark();
  query.addEventListener('change', notify);
  return () => query.removeEventListener('change', notify);
};

const storedTheme = (): Theme | null => {
  const stored = localStorage.getItem(KEY);
  return stored === 'light' || stored === 'dark' ? stored : null;
};

/** The system's theme, until the user switches. Switching back to it follows the system again. */
export const useTheme = () => {
  const system: Theme = useSyncExternalStore(onSystemChange, () => systemDark().matches)
    ? 'dark'
    : 'light';
  const [chosen, setChosen] = useState(storedTheme);
  const theme = chosen ?? system;

  useEffect(() => {
    if (chosen) {
      document.documentElement.dataset.theme = chosen;
      localStorage.setItem(KEY, chosen);
    } else {
      delete document.documentElement.dataset.theme;
      localStorage.removeItem(KEY);
    }
  }, [chosen]);

  const toggle = () => {
    const other: Theme = theme === 'dark' ? 'light' : 'dark';
    setChosen(other === system ? null : other);
  };
  return { theme, toggle };
};
