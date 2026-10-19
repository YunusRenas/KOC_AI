import { createBrowserRouter, Navigate } from "react-router";

import Shell from "./layout/Shell.jsx";
import LegacyPage from "./legacy/LegacyPage.jsx";
import DataHealthPage from "./pages-v2/DataHealthPage.jsx";
import NotFoundPage from "./pages-v2/NotFoundPage.jsx";
import PlayerPage from "./pages-v2/PlayerPage.jsx";
import SearchPage from "./pages-v2/SearchPage.jsx";

export const router = createBrowserRouter([
  { path: "/eski", element: <LegacyPage /> },
  {
    element: <Shell />,
    children: [
      { index: true, element: <Navigate to="/oyuncular" replace /> },
      { path: "oyuncular", element: <SearchPage /> },
      { path: "oyuncular/:id", element: <PlayerPage /> },
      { path: "veri", element: <DataHealthPage /> },
      { path: "*", element: <NotFoundPage /> },
    ],
  },
]);
