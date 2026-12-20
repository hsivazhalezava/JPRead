import { Outlet, Route, Routes } from 'react-router';
import { AppHeader } from './components/AppHeader';
import { Page } from './components/Page';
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
      <AppHeader />
      <main>
        <Routes>
          {/* These two show a lesson, which fills the window, so they set their own width. */}
          <Route path={AppRoute.TODAY} element={<TodayPage />} />
          <Route path={AppRoute.LESSON} element={<LessonPage />} />
          <Route element={<PageLayout />}>
            <Route path={AppRoute.MAKING} element={<MakingPage />} />
            <Route path="*" element={<h1>Page not found</h1>} />
          </Route>
          <Route element={<PageLayout wide />}>
            <Route path={AppRoute.LIBRARY} element={<LibraryPage />} />
            <Route path={AppRoute.WORDS} element={<WordsPage />} />
            <Route path={AppRoute.SETTINGS} element={<SettingsPage />} />
          </Route>
        </Routes>
      </main>
    </>
  );
};

interface PageLayoutProps {
  wide?: boolean;
}

const PageLayout = ({ wide }: PageLayoutProps) => {
  return (
    <Page wide={wide}>
      <Outlet />
    </Page>
  );
};
