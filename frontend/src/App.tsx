import { NavLink, Route, Routes } from 'react-router';
import styles from './App.module.css';
import { MakingPage } from './features/how-it-was-made/MakingPage';
import { LessonPage } from './features/lesson/LessonPage';
import { LibraryPage } from './features/library/LibraryPage';
import { SettingsPage } from './features/settings/SettingsPage';
import { TodayPage } from './features/today/TodayPage';

export const App = () => {
  return (
    <>
      <header>
        <nav className={styles.nav} aria-label="Main">
          <NavLink to="/" end>
            Today
          </NavLink>
          <NavLink to="/library">Library</NavLink>
          <NavLink to="/settings">Settings</NavLink>
        </nav>
      </header>
      <main>
        <Routes>
          <Route path="/" element={<TodayPage />} />
          <Route path="/library" element={<LibraryPage />} />
          <Route path="/lessons/:lessonId" element={<LessonPage />} />
          <Route path="/runs/:runId" element={<MakingPage />} />
          <Route path="/settings" element={<SettingsPage />} />
          <Route path="*" element={<h1>Page not found</h1>} />
        </Routes>
      </main>
    </>
  );
};
