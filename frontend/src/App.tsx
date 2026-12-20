import { Outlet, Route, Routes } from 'react-router';
import styles from './App.module.css';
import { AppHeader } from './components/AppHeader';
import { MakingPage } from './features/how-it-was-made/MakingPage';
import { LessonPage } from './features/lesson/LessonPage';
import { LibraryPage } from './features/library/LibraryPage';
import { SettingsPage } from './features/settings/SettingsPage';
import { TodayPage } from './features/today/TodayPage';
import { WordsPage } from './features/words/WordsPage';
import { classNames } from './utils/classNames';
import { AppRoute } from './utils/routes';

export const App = () => {
  return (
    <>
      <AppHeader />
      <Routes>
        <Route element={<Main />}>
          <Route path={AppRoute.TODAY} element={<TodayPage />} />
          <Route path={AppRoute.LESSON} element={<LessonPage />} />
          <Route path={AppRoute.MAKING} element={<MakingPage />} />
          <Route path="*" element={<h1>Page not found</h1>} />
        </Route>
        <Route element={<Main wide />}>
          <Route path={AppRoute.LIBRARY} element={<LibraryPage />} />
          <Route path={AppRoute.WORDS} element={<WordsPage />} />
          <Route path={AppRoute.SETTINGS} element={<SettingsPage />} />
        </Route>
      </Routes>
    </>
  );
};

interface MainProps {
  wide?: boolean;
}

const Main = ({ wide = false }: MainProps) => {
  return (
    <main className={classNames(styles.main, wide && styles.wide)}>
      <Outlet />
    </main>
  );
};
