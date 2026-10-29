import { lazy, Suspense } from "react";

import { Loading } from "./components/ui.jsx";

// Grafik kütüphanesi (Recharts) sadece bu sayfalarda; ilk açılışta yüklenmesin
const Player = lazy(() => import("./pages-v2/PlayerPage.jsx"));
const Discover = lazy(() => import("./pages-v2/DiscoverPage.jsx"));
const Compare = lazy(() => import("./pages-v2/ComparePage.jsx"));
const Watchlist = lazy(() => import("./pages-v2/WatchlistPage.jsx"));
const Opponent = lazy(() => import("./pages-v2/OpponentPage.jsx"));
const DataHealth = lazy(() => import("./pages-v2/DataHealthPage.jsx"));
const Rules = lazy(() => import("./pages-v2/RulesPage.jsx"));
const Briefing = lazy(() => import("./pages-v2/BriefingPage.jsx"));
const Legacy = lazy(() => import("./legacy/LegacyPage.jsx"));

function Bekle({ children }) {
  return (
    <Suspense fallback={<div className="mx-auto max-w-6xl"><Loading rows={6} /></div>}>
      {children}
    </Suspense>
  );
}

export function LazyPlayerPage() {
  return <Bekle><Player /></Bekle>;
}

export function LazyDiscoverPage() {
  return <Bekle><Discover /></Bekle>;
}

export function LazyComparePage() {
  return <Bekle><Compare /></Bekle>;
}

export function LazyWatchlistPage() {
  return <Bekle><Watchlist /></Bekle>;
}

export function LazyOpponentPage() {
  return <Bekle><Opponent /></Bekle>;
}

export function LazyDataHealthPage() {
  return <Bekle><DataHealth /></Bekle>;
}

export function LazyLegacyPage() {
  return <Bekle><Legacy /></Bekle>;
}

export function LazyRulesPage() {
  return <Bekle><Rules /></Bekle>;
}

export function LazyBriefingPage() {
  return <Bekle><Briefing /></Bekle>;
}
