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
const AdminUsers = lazy(() => import("./pages-v2/admin/UsersPage.jsx"));
const AdminSystem = lazy(() => import("./pages-v2/admin/SystemPage.jsx"));
const AdminQuestions = lazy(() => import("./pages-v2/admin/QuestionsPage.jsx"));
const Briefing = lazy(() => import("./pages-v2/BriefingPage.jsx"));
// VITE_ESKI_ARAYUZ=0 derlemesinde koşul derleme anında yanlışa sabitlenir; eski arayüz pakete girmez
const Legacy = import.meta.env.VITE_ESKI_ARAYUZ !== "0" ? lazy(() => import("./legacy/LegacyPage.jsx")) : null;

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
  return Legacy ? <Bekle><Legacy /></Bekle> : null;
}

export function LazyRulesPage() {
  return <Bekle><Rules /></Bekle>;
}

export function LazyAdminUsersPage() {
  return <Bekle><AdminUsers /></Bekle>;
}

export function LazyAdminQuestionsPage() {
  return <Bekle><AdminQuestions /></Bekle>;
}

export function LazyAdminSystemPage() {
  return <Bekle><AdminSystem /></Bekle>;
}

export function LazyBriefingPage() {
  return <Bekle><Briefing /></Bekle>;
}
