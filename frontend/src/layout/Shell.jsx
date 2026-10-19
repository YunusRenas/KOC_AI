import clsx from "clsx";
import { Activity, History, Moon, Search, Sun } from "lucide-react";
import { useState } from "react";
import { NavLink, Outlet } from "react-router";

const MENU = [
  { to: "/oyuncular", label: "Oyuncu ara", icon: Search },
  { to: "/veri", label: "Veri sağlığı", icon: Activity },
];

function useTema() {
  const [tema, setTema] = useState(() => document.documentElement.dataset.theme || "dark");

  function degistir() {
    const yeni = tema === "dark" ? "light" : "dark";
    document.documentElement.dataset.theme = yeni;

    try {
      localStorage.setItem("koc-tema", yeni);
    } catch {
      /* gizli pencerede depolama kapalı olabilir */
    }

    setTema(yeni);
  }

  return [tema, degistir];
}

// Orta yuvarlak + orta çizgi: logodaki saha işareti
function Mark({ className }) {
  return (
    <svg viewBox="0 0 32 32" className={className} aria-hidden>
      <rect x="1.5" y="1.5" width="29" height="29" rx="2" fill="none" stroke="currentColor" strokeWidth="1.5" />
      <line x1="16" y1="1.5" x2="16" y2="30.5" stroke="currentColor" strokeWidth="1.5" />
      <circle cx="16" cy="16" r="6" fill="none" stroke="var(--accent)" strokeWidth="2" />
    </svg>
  );
}

function TemaDugmesi({ tema, degistir, className }) {
  const Ikon = tema === "dark" ? Sun : Moon;
  const etiket = tema === "dark" ? "Açık temaya geç" : "Koyu temaya geç";

  return (
    <button
      type="button"
      onClick={degistir}
      aria-label={etiket}
      title={etiket}
      className={clsx("grid size-9 place-items-center rounded-sm text-muted hover:bg-panel-2 hover:text-text", className)}
    >
      <Ikon className="size-4" aria-hidden />
    </button>
  );
}

export default function Shell() {
  const [tema, degistir] = useTema();

  return (
    <div className="min-h-dvh lg:grid lg:grid-cols-[13.5rem_1fr]">
      {/* Masaüstü: sol menü */}
      <aside className="sticky top-0 hidden h-dvh flex-col border-r border-line bg-panel px-3 py-5 lg:flex">
        <div className="mb-8 flex items-center gap-2.5 px-2">
          <Mark className="size-7 text-text" />
          <span className="font-display text-xl font-bold tracking-wide">KOÇ AI</span>
        </div>

        <nav aria-label="Ana menü" className="flex flex-col gap-1">
          {MENU.map(({ to, label, icon: Icon }) => (
            <NavLink
              key={to}
              to={to}
              className={({ isActive }) =>
                clsx(
                  "flex items-center gap-3 rounded-sm px-2.5 py-2 text-[15px]",
                  isActive
                    ? "bg-accent-soft text-text shadow-[inset_2px_0_0_var(--accent)]"
                    : "text-muted hover:bg-panel-2 hover:text-text",
                )
              }
            >
              <Icon className="size-4" aria-hidden />
              {label}
            </NavLink>
          ))}
        </nav>

        <div className="mt-auto flex items-center justify-between border-t border-line px-1 pt-3">
          <a href="/eski" className="flex items-center gap-2 text-sm text-muted hover:text-text">
            <History className="size-4" aria-hidden /> Eski ekranlar
          </a>
          <TemaDugmesi tema={tema} degistir={degistir} />
        </div>
      </aside>

      {/* Tablet / telefon: üst şerit */}
      <header className="sticky top-0 z-20 flex items-center justify-between border-b border-line bg-bg/90 px-4 py-2.5 backdrop-blur lg:hidden">
        <div className="flex items-center gap-2">
          <Mark className="size-6 text-text" />
          <span className="font-display text-lg font-bold tracking-wide">KOÇ AI</span>
        </div>
        <TemaDugmesi tema={tema} degistir={degistir} />
      </header>

      <main className="min-w-0 px-4 pb-24 pt-5 sm:px-6 lg:px-10 lg:pb-12 lg:pt-8">
        <Outlet />
      </main>

      {/* Tablet / telefon: alt sekme çubuğu */}
      <nav
        aria-label="Ana menü"
        className="fixed inset-x-0 bottom-0 z-20 grid grid-cols-3 border-t border-line bg-panel pb-[env(safe-area-inset-bottom)] lg:hidden"
      >
        {MENU.map(({ to, label, icon: Icon }) => (
          <NavLink
            key={to}
            to={to}
            className={({ isActive }) =>
              clsx(
                "flex flex-col items-center gap-0.5 py-2 text-xs",
                isActive ? "text-accent" : "text-muted",
              )
            }
          >
            <Icon className="size-5" aria-hidden />
            {label}
          </NavLink>
        ))}
        <a href="/eski" className="flex flex-col items-center gap-0.5 py-2 text-xs text-muted">
          <History className="size-5" aria-hidden />
          Eski ekranlar
        </a>
      </nav>
    </div>
  );
}
