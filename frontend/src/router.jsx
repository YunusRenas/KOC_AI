import { createBrowserRouter, Navigate } from "react-router";

import { OturumGerekli, YoneticiGerekli } from "./auth/Koruyucu.jsx";
import Shell from "./layout/Shell.jsx";
import {
  LazyAdminQuestionsPage, LazyAdminSystemPage, LazyAdminUsersPage, LazyBriefingPage, LazyComparePage, LazyDataHealthPage, LazyDiscoverPage, LazyLegacyPage, LazyOpponentPage, LazyPlayerPage,
  LazyRulesPage, LazyWatchlistPage,
} from "./lazyPages.jsx";
import LoginPage from "./pages-v2/LoginPage.jsx";
import NotFoundPage from "./pages-v2/NotFoundPage.jsx";
import PasswordPage from "./pages-v2/PasswordPage.jsx";
import SearchPage from "./pages-v2/SearchPage.jsx";

// VITE_ESKI_ARAYUZ=0 ile derlenince koşul derleme anında sabitlenir: /eski yolu ve tembel yüklemesi pakete girmez
const ESKI_ARAYUZ = import.meta.env.VITE_ESKI_ARAYUZ !== "0";

export const router = createBrowserRouter([
  { path: "/giris", element: <OturumGerekli><LoginPage /></OturumGerekli> },
  { path: "/sifre", element: <OturumGerekli><PasswordPage /></OturumGerekli> },
  ...(ESKI_ARAYUZ ? [{ path: "/eski", element: <OturumGerekli><LazyLegacyPage /></OturumGerekli> }] : []),
  {
    element: <OturumGerekli><Shell /></OturumGerekli>,
    children: [
      { index: true, element: <Navigate to="/oyuncular" replace /> },
      { path: "oyuncular", element: <SearchPage /> },
      { path: "oyuncular/:id", element: <LazyPlayerPage /> },
      { path: "kesif", element: <LazyDiscoverPage /> },
      { path: "karsilastir", element: <LazyComparePage /> },
      { path: "izleme", element: <LazyWatchlistPage /> },
      { path: "rakip", element: <LazyOpponentPage /> },
      { path: "kurallar", element: <LazyRulesPage /> },
      { path: "veri", element: <YoneticiGerekli><LazyDataHealthPage /></YoneticiGerekli> },
      { path: "yonetim/hesaplar", element: <YoneticiGerekli><LazyAdminUsersPage /></YoneticiGerekli> },
      { path: "yonetim/sorular", element: <YoneticiGerekli><LazyAdminQuestionsPage /></YoneticiGerekli> },
      { path: "yonetim/sistem", element: <YoneticiGerekli><LazyAdminSystemPage /></YoneticiGerekli> },
      { path: "brifing", element: <LazyBriefingPage /> },
      { path: "*", element: <NotFoundPage /> },
    ],
  },
]);
