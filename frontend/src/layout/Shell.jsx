import clsx from "clsx";
import { useQuery } from "@tanstack/react-query";
import { Activity, Bell, BookOpen, Columns3, Compass, History, KeyRound, LogOut, MessageCircleQuestion, MessageSquare, MoreHorizontal, Moon, Search, Server, Star, Sun, Swords, Users } from "lucide-react";
import { useEffect, useRef, useState } from "react";
import { useTranslation } from "react-i18next";
import { Link, NavLink, Outlet } from "react-router";

import { api } from "../api/client";
import AssistantPanel from "../assistant/AssistantPanel";
import { useOturum } from "../auth/Oturum";
import { escPaneliKapatsin } from "../assistant/kisayol";
import { useSayfaBaglami } from "../assistant/sayfaBaglami";
import { dilDegistir } from "../i18n";

// alt: telefonda alt sekme çubuğunda görünür; diğerleri telefonda üst şeritte simge olur
const MENU = [
  { to: "/oyuncular", label: "nav.search", icon: Search, alt: true },
  { to: "/kesif", label: "nav.discover", icon: Compass, alt: true },
  { to: "/karsilastir", label: "nav.compare", icon: Columns3, alt: true },
  { to: "/izleme", label: "nav.watchlist", icon: Star, alt: true },
  { to: "/rakip", label: "nav.opponent", icon: Swords, alt: true },
  { to: "/kurallar", label: "nav.rules", icon: BookOpen, alt: false },
  { to: "/yonetim/hesaplar", label: "nav.users", icon: Users, alt: false, yonetici: true },
  { to: "/yonetim/sorular", label: "nav.questions", icon: MessageCircleQuestion, alt: false, yonetici: true },
  { to: "/yonetim/sistem", label: "nav.system", icon: Server, alt: false, yonetici: true },
  { to: "/veri", label: "nav.dataHealth", icon: Activity, alt: false, yonetici: true },
];
// Yönetici alanı koça gösterilmez (arka uç da kapatır)
const menuGoster = (menu, kullanici) => menu.filter((m) => !m.yonetici || kullanici?.role === "yonetici");
const ESKI_ARAYUZ = import.meta.env.VITE_ESKI_ARAYUZ !== "0";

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

const ikonDugme = "grid size-9 place-items-center rounded-sm text-muted hover:bg-panel-2 hover:text-text";

// Kullanıcı: ad, şifre değiştir, çıkış
function KullaniciMenusu() {
  const { t } = useTranslation();
  const { kullanici, cikisYap } = useOturum();

  return (
    <div className="flex items-center gap-1">
      <span className="hidden max-w-24 truncate text-sm text-muted xl:inline" title={kullanici?.username}>{kullanici?.username}</span>
      <Link to="/sifre" aria-label={t("auth.changePassword")} title={t("auth.changePassword")} className={ikonDugme}>
        <KeyRound className="size-4" aria-hidden />
      </Link>
      <button type="button" onClick={cikisYap} aria-label={t("auth.logout")} title={t("auth.logout")} className={ikonDugme}>
        <LogOut className="size-4" aria-hidden />
      </button>
    </div>
  );
}

function Ayarlar({ tema, degistir }) {
  const { t, i18n } = useTranslation();
  const Ikon = tema === "dark" ? Sun : Moon;
  const temaEtiket = tema === "dark" ? t("nav.toLight") : t("nav.toDark");

  return (
    <div className="flex items-center gap-1">
      <button
        type="button"
        onClick={() => dilDegistir(i18n.language === "tr" ? "en" : "tr")}
        aria-label={t("nav.language")}
        title={t("nav.language")}
        className={clsx(ikonDugme, "font-display text-sm font-semibold")}
      >
        {t("nav.languageShort")}
      </button>
      <button type="button" onClick={degistir} aria-label={temaEtiket} title={temaEtiket} className={ikonDugme}>
        <Ikon className="size-4" aria-hidden />
      </button>
    </div>
  );
}

// Telefon: üst şeritte sığmayan düğmelerin toplandığı "Diğer" menüsü
function DigerMenusu({ ustMenu, tema, degistir }) {
  const { t, i18n } = useTranslation();
  const { cikisYap } = useOturum();
  const [acik, setAcik] = useState(false);
  const kapRef = useRef(null);
  const dugmeRef = useRef(null);
  const Ikon = tema === "dark" ? Sun : Moon;
  const temaEtiket = tema === "dark" ? t("nav.toLight") : t("nav.toDark");

  useEffect(() => {
    if (!acik) return undefined;
    function disTik(e) {
      if (kapRef.current && !kapRef.current.contains(e.target)) setAcik(false);
    }
    function tus(e) {
      if (e.key === "Escape") {
        setAcik(false);
        dugmeRef.current?.focus();
      }
    }
    document.addEventListener("pointerdown", disTik);
    document.addEventListener("keydown", tus);
    return () => {
      document.removeEventListener("pointerdown", disTik);
      document.removeEventListener("keydown", tus);
    };
  }, [acik]);

  const satir = "flex w-full items-center gap-3 rounded-sm px-3 py-2 text-left text-sm text-muted hover:bg-panel-2 hover:text-text";
  const kapat = () => setAcik(false);

  return (
    <div ref={kapRef} className="relative">
      <button ref={dugmeRef} type="button" onClick={() => setAcik((a) => !a)} aria-label={t("nav.more")} title={t("nav.more")}
              aria-expanded={acik} aria-haspopup="menu" className={ikonDugme}>
        <MoreHorizontal className="size-4" aria-hidden />
      </button>
      {acik && (
        <div role="menu" className="absolute right-0 top-full z-30 mt-2 w-56 max-w-[calc(100vw-2rem)] rounded-sm border border-line bg-panel p-1 shadow-lg">
          {ustMenu.map(({ to, label, icon: Icon }) => (
            <NavLink key={to} to={to} role="menuitem" onClick={kapat}
                     className={({ isActive }) => clsx(satir, isActive && "text-accent")}>
              <Icon className="size-4 shrink-0" aria-hidden />{t(label)}
            </NavLink>
          ))}
          {ESKI_ARAYUZ && (
            <a href="/eski" role="menuitem" onClick={kapat} className={satir}>
              <History className="size-4 shrink-0" aria-hidden />{t("nav.legacy")}
            </a>
          )}
          <Link to="/sifre" role="menuitem" onClick={kapat} className={satir}>
            <KeyRound className="size-4 shrink-0" aria-hidden />{t("auth.changePassword")}
          </Link>
          <button type="button" role="menuitem" onClick={() => { kapat(); cikisYap(); }} className={satir}>
            <LogOut className="size-4 shrink-0" aria-hidden />{t("auth.logout")}
          </button>
          <button type="button" role="menuitem" onClick={() => { kapat(); dilDegistir(i18n.language === "tr" ? "en" : "tr"); }} className={satir}>
            <span className="grid size-4 shrink-0 place-items-center font-display text-xs font-semibold" aria-hidden>{t("nav.languageShort")}</span>
            {t("nav.language")}
          </button>
          <button type="button" role="menuitem" onClick={() => { kapat(); degistir(); }} className={satir}>
            <Ikon className="size-4 shrink-0" aria-hidden />{temaEtiket}
          </button>
        </div>
      )}
    </div>
  );
}

// Okunmamış brifing olayları: açılışta, pencereye dönünce ve 5 dakikada bir
function useOkunmamis() {
  const sorgu = useQuery({
    queryKey: ["briefing-unread"],
    queryFn: ({ signal }) => api.briefingUnread({ signal }),
    refetchInterval: 5 * 60 * 1000,
    refetchOnWindowFocus: true,
  });
  return sorgu.data?.count ?? 0;
}

function Rozet({ sayi, className }) {
  if (!sayi) return null;
  return (
    <span aria-hidden className={clsx("num min-w-5 rounded-full bg-accent px-1.5 text-center text-xs font-semibold leading-5 text-accent-ink", className)}>
      {sayi > 99 ? "99+" : sayi}
    </span>
  );
}

// Asistan paneli: Ctrl+K (Mac'te ⌘K) aç/kapa, Esc kapatır; açılınca imleç soru kutusuna,
// kapanınca odak açan düğmeye döner
function useAsistanPaneli() {
  const [acik, setAcik] = useState(false);
  const girdiRef = useRef(null);
  const panelRef = useRef(null);
  const oncekiOdak = useRef(null);

  function ac() {
    oncekiOdak.current = document.activeElement;
    setAcik(true);
  }

  function kapat() {
    setAcik(false);
    oncekiOdak.current?.focus?.();
  }

  useEffect(() => {
    function tus(e) {
      if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === "k") {
        e.preventDefault();                       // tarayıcının kendi Ctrl+K aramasını engelle
        acik ? kapat() : ac();
      } else if (e.key === "Escape" && acik && escPaneliKapatsin(e, document.activeElement, panelRef.current, document.body)) {
        kapat();
      }
    }
    window.addEventListener("keydown", tus);
    return () => window.removeEventListener("keydown", tus);
  });

  useEffect(() => {
    if (acik) girdiRef.current?.focus();
  }, [acik]);

  return { acik, ac, kapat, girdiRef, panelRef };
}

export default function Shell() {
  const { t } = useTranslation();
  const [tema, degistir] = useTema();
  const asistan = useAsistanPaneli();
  const baglam = useSayfaBaglami();
  const okunmamis = useOkunmamis();
  const { kullanici } = useOturum();
  const menu = menuGoster(MENU, kullanici);
  const altMenu = menu.filter((m) => m.alt);
  const ustMenu = menu.filter((m) => !m.alt);
  const brifingEtiket = okunmamis ? t("nav.briefingUnread", { count: okunmamis }) : t("nav.briefing");

  return (
    <div className="min-h-dvh lg:grid lg:grid-cols-[13.5rem_1fr]">
      {/* Masaüstü: sol menü */}
      <aside className="sticky top-0 hidden h-dvh flex-col border-r border-line bg-panel px-3 py-5 lg:flex">
        <div className="mb-8 flex items-center gap-2.5 px-2">
          <Mark className="size-7 text-text" />
          <span className="font-display text-xl font-bold tracking-wide">KOÇ AI</span>
        </div>

        <button
          type="button"
          onClick={asistan.acik ? asistan.kapat : asistan.ac}
          aria-expanded={asistan.acik}
          title={t("assistant.open")}
          className="mb-5 flex items-center gap-3 rounded-sm border border-line px-2.5 py-2 text-[15px] text-muted hover:border-accent hover:text-text"
        >
          <MessageSquare className="size-4" aria-hidden />
          {t("assistant.title")}
          <kbd className="ml-auto font-display text-xs text-muted">{t("assistant.shortcut")}</kbd>
        </button>

        <nav aria-label={t("nav.mainMenu")} className="flex flex-col gap-1">
          <NavLink
            to="/brifing"
            aria-label={brifingEtiket}
            className={({ isActive }) =>
              clsx(
                "mb-2 flex items-center gap-3 rounded-sm px-2.5 py-2 text-[15px]",
                isActive
                  ? "bg-accent-soft text-text shadow-[inset_2px_0_0_var(--accent)]"
                  : "text-muted hover:bg-panel-2 hover:text-text",
              )
            }
          >
            <Bell className="size-4" aria-hidden />
            {t("nav.briefing")}
            <Rozet sayi={okunmamis} className="ml-auto" />
          </NavLink>
          {menu.map(({ to, label, icon: Icon }) => (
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
              {t(label)}
            </NavLink>
          ))}
        </nav>

        <div className="mt-auto space-y-2 border-t border-line px-1 pt-3">
          <div className="flex items-center justify-between">
            <KullaniciMenusu />
            <Ayarlar tema={tema} degistir={degistir} />
          </div>
          {ESKI_ARAYUZ && (
            <a href="/eski" className="flex items-center gap-2 text-sm text-muted hover:text-text">
              <History className="size-4" aria-hidden /> {t("nav.legacy")}
            </a>
          )}
        </div>
      </aside>

      {/* Tablet / telefon: üst şerit */}
      <header className="sticky top-0 z-20 flex items-center justify-between border-b border-line bg-bg/90 px-4 py-2.5 backdrop-blur lg:hidden">
        <div className="flex items-center gap-2">
          <Mark className="size-6 text-text" />
          <span className="font-display text-lg font-bold tracking-wide">KOÇ AI</span>
        </div>
        <div className="flex items-center gap-1">
          <button type="button" onClick={asistan.ac} aria-label={t("assistant.open")} title={t("assistant.open")}
                  aria-expanded={asistan.acik} className={ikonDugme}>
            <MessageSquare className="size-4" aria-hidden />
          </button>
          <NavLink to="/brifing" aria-label={brifingEtiket} title={brifingEtiket}
                   className={({ isActive }) => clsx(ikonDugme, "relative", isActive && "text-accent")}>
            <Bell className="size-4" aria-hidden />
            <Rozet sayi={okunmamis} className="absolute -right-1 -top-1" />
          </NavLink>
          <DigerMenusu ustMenu={ustMenu} tema={tema} degistir={degistir} />
        </div>
      </header>

      <main className={clsx("min-w-0 px-4 pb-24 pt-5 sm:px-6 lg:px-10 lg:pb-12 lg:pt-8",
                            asistan.acik && "lg:pr-[calc(400px+2.5rem)]")}>
        <Outlet />
      </main>

      <AssistantPanel acik={asistan.acik} onKapat={asistan.kapat} sayfa={baglam.sayfa} onEtiketKapat={baglam.kapat}
                      girdiRef={asistan.girdiRef} panelRef={asistan.panelRef} />

      {/* Tablet / telefon: alt sekme çubuğu */}
      <nav
        aria-label={t("nav.mainMenu")}
        className="fixed inset-x-0 bottom-0 z-20 flex border-t border-line bg-panel pb-[env(safe-area-inset-bottom)] lg:hidden"
      >
        {altMenu.map(({ to, label, icon: Icon }) => (
          <NavLink
            key={to}
            to={to}
            className={({ isActive }) =>
              clsx("flex min-w-0 flex-1 flex-col items-center gap-0.5 px-1 py-2 text-center text-xs leading-tight",
                   isActive ? "text-accent" : "text-muted")
            }
          >
            <Icon className="size-5" aria-hidden />
            {t(label)}
          </NavLink>
        ))}
      </nav>
    </div>
  );
}
