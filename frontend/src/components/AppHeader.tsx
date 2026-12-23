import { Link, NavLink } from 'react-router';
import { useTheme } from '../hooks/useTheme';
import { AppRoute } from '../utils/routes';
import { Button } from './Button';
import styles from './AppHeader.module.css';

export const AppHeader = () => {
  const { theme, toggle } = useTheme();
  return (
    <header className={styles.header}>
      <Link to={AppRoute.TODAY} className={styles.name}>
        Japanese Daily Digest
      </Link>
      <nav className={styles.nav} aria-label="Main">
        <NavLink to={AppRoute.TODAY} end>
          Today
        </NavLink>
        <NavLink to={AppRoute.LIBRARY}>Library</NavLink>
        <NavLink to={AppRoute.WORDS}>Words & Grammar</NavLink>
        <NavLink to={AppRoute.SETTINGS}>Settings</NavLink>
      </nav>
      <Button className={styles.theme} onClick={toggle}>
        {theme === 'dark' ? 'Light theme' : 'Dark theme'}
      </Button>
    </header>
  );
};
