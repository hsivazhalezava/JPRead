import { NavLink, Route, Routes } from 'react-router';
import styles from './App.module.css';
import { MakingPage } from './features/how-it-was-made/MakingPage';
import { LessonPage } from './features/lesson/LessonPage';
import { LibraryPage } from './features/library/LibraryPage';
import { SettingsPage } from './features/settings/SettingsPage';
import { TodayPage } from './features/today/TodayPage';
import { WordsPage } from './features/words/WordsPage';
import { AppRoute } from './utils/routes';

export const App = () => {
  return (
    <>
      <header>
        <nav className={styles.nav} aria-label="Main">
          <NavLink to={AppRoute.TODAY} end>
            Today
          </NavLink>
          <NavLink to={AppRoute.LIBRARY}>Library</NavLink>
          <NavLink to={AppRoute.WORDS}>Words</NavLink>
          <NavLink to={AppRoute.SETTINGS}>Settings</NavLink>
        </nav>
      </header>
      <main>
        <Routes>
          <Route path={AppRoute.TODAY} element={<TodayPage />} />
          <Route path={AppRoute.LIBRARY} element={<LibraryPage />} />
          <Route path={AppRoute.LESSON} element={<LessonPage />} />
          <Route path={AppRoute.MAKING} element={<MakingPage />} />
          <Route path={AppRoute.WORDS} element={<WordsPage />} />
          <Route path={AppRoute.SETTINGS} element={<SettingsPage />} />
          <Route path="*" element={<h1>Page not found</h1>} />
        </Routes>
      </main>
    </>
  );
};
