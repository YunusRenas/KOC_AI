import { createBrowserRouter, Navigate } from "react-router";

import Shell from "./layout/Shell.jsx";
import {
  LazyBriefingPage, LazyComparePage, LazyDataHealthPage, LazyDiscoverPage, LazyLegacyPage, LazyOpponentPage, LazyPlayerPage,
  LazyRulesPage, LazyWatchlistPage,
} from "./lazyPages.jsx";
import NotFoundPage from "./pages-v2/NotFoundPage.jsx";
import SearchPage from "./pages-v2/SearchPage.jsx";

export const router = createBrowserRouter([
  { path: "/eski", element: <LazyLegacyPage /> },
  {
    element: <Shell />,
    children: [
      { index: true, element: <Navigate to="/oyuncular" replace /> },
      { path: "oyuncular", element: <SearchPage /> },
      { path: "oyuncular/:id", element: <LazyPlayerPage /> },
      { path: "kesif", element: <LazyDiscoverPage /> },
      { path: "karsilastir", element: <LazyComparePage /> },
      { path: "izleme", element: <LazyWatchlistPage /> },
      { path: "rakip", element: <LazyOpponentPage /> },
      { path: "kurallar", element: <LazyRulesPage /> },
      { path: "veri", element: <LazyDataHealthPage /> },
      { path: "brifing", element: <LazyBriefingPage /> },
      { path: "*", element: <NotFoundPage /> },
    ],
  },
]);
