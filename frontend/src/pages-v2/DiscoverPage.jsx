import { useQuery } from "@tanstack/react-query";
import clsx from "clsx";
import { X } from "lucide-react";
import { useMemo, useRef, useState } from "react";
import { useTranslation } from "react-i18next";
import { Link, useSearchParams } from "react-router";

import { api } from "../api/client";
import { PlayerPicker } from "../components/picker";
import { DataLevel, Empty, ErrorBox, Loading } from "../components/ui";
import { WatchButton } from "../components/watch";
import { useDomain, useFormat } from "../i18n";
import { BUTCELER } from "../lib/stats";

const BOLGELER = ["turkey", "top5", "europe2", "balkans", "south_america"];
const ALT_POZISYON = {
  Goalkeeper: ["Goalkeeper"],
  Defender: ["Centre-Back", "Left-Back", "Right-Back"],
  Midfield: ["Defensive Midfield", "Central Midfield", "Attacking Midfield", "Left Midfield", "Right Midfield"],
  Attack: ["Left Winger", "Right Winger", "Centre-Forward", "Second Striker"],
};
const VARSAYILAN_AGIRLIK = { performance: 45, value: 25, potential: 15, risk: 15 };
const DAKIKALAR = [0, 450, 900, 1500];
// Koşuya göre sıralama (adres çubuğunda sort=…): sezon koşu verisi olan ligler (Premier Lig, Bundesliga, 2. Bundesliga)
const SIRALAMALAR = {
  distance: { sort_stat: "physical_metrics_distance_covered", sort_per90: true },
  sprints: { sort_stat: "physical_metrics_number_of_sprints", sort_per90: true },
  topSpeed: { sort_stat: "physical_metrics_topspeed" },
};

// Adres çubuğundaki filtreler ↔ istek gövdesi
function istekOlustur(p) {
  const liste = (k) => (p.get(k) ? p.get(k).split(",") : null);
  const sayi = (k) => (p.get(k) ? Number(p.get(k)) : null);
  const agirlik = Object.fromEntries(
    Object.entries(VARSAYILAN_AGIRLIK).map(([k, v]) => [k, (p.get(`w_${k}`) ? Number(p.get(`w_${k}`)) : v) / 100]),
  );

  return {
    position: p.get("position") || null,
    sub_positions: liste("sub"),
    age_min: sayi("age_min"),
    age_max: sayi("age_max"),
    max_value: sayi("max_value"),
    regions: liste("regions"),
    foot: p.get("foot") || null,
    min_minutes: p.get("min_minutes") ? Number(p.get("min_minutes")) : 450,
    exclude_injured: p.get("injured") !== "1",
    similar_to: sayi("similar_to"),
    ...(SIRALAMALAR[p.get("sort")] ?? {}),
    weights: agirlik,
    limit: 30,
  };
}

function Etiket({ children }) {
  return <span className="text-xs text-muted">{children}</span>;
}

function Cip({ secili, onClick, children }) {
  return (
    <button
      type="button"
      aria-pressed={secili}
      onClick={onClick}
      className={clsx(
        "rounded-sm border px-2.5 py-1 text-sm",
        secili ? "border-accent bg-accent-soft text-text" : "border-line text-muted hover:border-line-strong hover:text-text",
      )}
    >
      {children}
    </button>
  );
}

function BenzerSecici({ secili, onSec }) {
  const { t } = useTranslation();
  const hedef = useQuery({
    queryKey: ["player", String(secili)],
    queryFn: ({ signal }) => api.player(secili, { signal }),
    enabled: Boolean(secili),
  });

  if (secili) {
    return (
      <div className="flex items-center gap-2 rounded-sm border border-accent bg-accent-soft px-3 py-2 text-sm">
        <span className="flex-1 truncate">{hedef.data?.player.name ?? "…"}</span>
        <button type="button" onClick={() => onSec(null)} className="inline-flex items-center gap-1 text-muted hover:text-text">
          <X className="size-3.5" aria-hidden /> {t("discover.clearSimilar")}
        </button>
      </div>
    );
  }

  return <PlayerPicker onSelect={onSec} placeholder={t("discover.similarPlaceholder")} label={t("discover.similarTo")} />;
}

function Neden({ n }) {
  const { t } = useTranslation();
  const f = useFormat();
  const olumsuz = ["overvalued", "overvalued_strong", "injury_risk_high", "value_uncertain", "limited_data"].includes(n.key);
  const metin = t(`reason.${n.key}`, {
    pct: n.pct ?? (n.score != null ? Math.round(n.score * 100) : n.p != null ? Math.round(n.p * 100) : undefined),
    ratio: n.ratio != null ? f.ondalik(n.ratio, 1) : undefined,
  });

  return (
    <li className={clsx("text-sm", olumsuz ? "text-warn" : "text-text")}>
      <span aria-hidden className={olumsuz ? "text-warn" : "text-accent"}>{olumsuz ? "− " : "+ "}</span>
      {metin}
    </li>
  );
}

function SiraDegeri({ o, sirala }) {
  const { t } = useTranslation();
  const f = useFormat();
  if (!sirala || o.stat_value == null) return null;
  const v = sirala === "distance" ? f.ondalik(o.stat_value / 1000, 1) : f.ondalik(o.stat_value, 1);
  return <p className="mt-0.5 text-sm text-accent">{t(`discover.sortValue.${sirala}`, { v })}</p>;
}

function Sonuc({ o, sira, sirala }) {
  const { t } = useTranslation();
  const f = useFormat();
  const d = useDomain();
  const rol = d.roleName(o.position, o.role);

  return (
    <li className="grid grid-cols-[2rem_minmax(0,1fr)] gap-x-3 gap-y-3 border-b border-line py-4 sm:grid-cols-[2.5rem_minmax(0,1fr)_14rem]">
      <span className="num text-2xl leading-7 text-muted">{sira}</span>
      <div className="min-w-0">
        <div className="flex flex-wrap items-baseline gap-x-3 gap-y-1">
          <Link to={`/oyuncular/${o.player_id}`} className="font-display text-xl font-semibold tracking-wide hover:text-accent">
            {o.name}
          </Link>
          <span className="text-sm text-muted">{o.age}, {d.positionName(o)}</span>
        </div>
        <p className="mt-0.5 flex flex-wrap items-center gap-2 text-sm text-muted">
          <DataLevel level={o.data_level} />
          <span className="text-text">{o.club ?? "—"}</span>
          <span>{o.competition}</span>
        </p>
        {rol && <p className="mt-0.5 text-xs text-muted">{rol}</p>}
        <SiraDegeri o={o} sirala={sirala} />
        <ul className="mt-2 space-y-0.5">{o.reasons.map((n) => <Neden key={n.key} n={n} />)}</ul>
      </div>
      <div className="col-start-2 text-sm sm:col-start-auto sm:text-right">
        <div className="num text-lg">{f.euro(o.market_value_eur)}</div>
        {o.fair_value_eur && o.confidence !== "low" && (
          <div className="text-xs text-muted">{t("discover.fair", { value: f.euro(o.fair_value_eur) })}</div>
        )}
        <div className="mt-2 flex items-center gap-2 sm:justify-end">
          <Etiket>{t("discover.score")}</Etiket>
          <div className="h-1.5 w-24 rounded-full bg-panel-2" aria-hidden>
            <div className="h-full rounded-full bg-accent" style={{ width: `${Math.round(o.score * 100)}%` }} />
          </div>
          <span className="num">{Math.round(o.score * 100)}</span>
        </div>
        <WatchButton id={o.player_id} compact className="mt-2" />
      </div>
    </li>
  );
}

export default function DiscoverPage() {
  const { t } = useTranslation();
  const f = useFormat();
  const d = useDomain();
  const [params, setParams] = useSearchParams();
  const [gonderilen, setGonderilen] = useState(() => (params.toString() ? istekOlustur(params) : null));
  // Gönderilmiş istekteki sıralama (formda seçilip henüz aranmamış sıralama sonuçları etiketlemesin)
  const gonderilenSira = Object.keys(SIRALAMALAR).find((k) => SIRALAMALAR[k].sort_stat === gonderilen?.sort_stat) ?? null;
  const sonucAlani = useRef(null);

  function ayarla(anahtar, deger) {
    const yeni = new URLSearchParams(params);
    deger === null || deger === "" || deger === undefined ? yeni.delete(anahtar) : yeni.set(anahtar, String(deger));
    if (anahtar === "position") yeni.delete("sub");
    setParams(yeni, { replace: true });
  }

  function listeyiDegistir(anahtar, oge) {
    const mevcut = params.get(anahtar) ? params.get(anahtar).split(",") : [];
    const yeni = mevcut.includes(oge) ? mevcut.filter((x) => x !== oge) : [...mevcut, oge];
    ayarla(anahtar, yeni.join(",") || null);
  }

  const istek = useMemo(() => istekOlustur(params), [params]);
  const sonuc = useQuery({
    queryKey: ["recommend", gonderilen],
    queryFn: ({ signal }) => api.recommend(gonderilen, { signal }),
    enabled: gonderilen !== null,
  });

  const pozisyon = params.get("position") ?? "";
  const altlar = params.get("sub") ? params.get("sub").split(",") : [];
  const bolgeler = params.get("regions") ? params.get("regions").split(",") : [];
  const yaslar = Array.from({ length: 27 }, (_, i) => 16 + i);
  const secim = "h-9 rounded-sm border border-line bg-panel px-2 text-sm text-text";

  return (
    <div className="mx-auto max-w-6xl">
      <header className="mb-6">
        <h1 className="font-display text-4xl font-bold tracking-wide sm:text-5xl">{t("discover.title")}</h1>
        <p className="mt-1 max-w-2xl text-muted">{t("discover.subtitle")}</p>
      </header>

      <div className="grid gap-8 lg:grid-cols-[19rem_minmax(0,1fr)]">
        <form
          className="space-y-5"
          onSubmit={(e) => {
            e.preventDefault();
            setGonderilen(istek);
            // Form tek sütunda (telefon/tablet) uzun: sonuçlara kaydır
            if (!window.matchMedia("(min-width: 64rem)").matches) sonucAlani.current?.scrollIntoView({ behavior: "smooth" });
          }}
          aria-label={t("discover.profile")}
        >
          <label className="flex flex-col gap-1">
            <Etiket>{t("search.position")}</Etiket>
            <select value={pozisyon} onChange={(e) => ayarla("position", e.target.value)} className={secim}>
              <option value="">{t("search.all")}</option>
              {Object.entries(d.position).map(([k, ad]) => <option key={k} value={k}>{ad}</option>)}
            </select>
          </label>

          {pozisyon && ALT_POZISYON[pozisyon].length > 1 && (
            <fieldset>
              <legend className="mb-1.5 text-xs text-muted">{t("discover.subPositions")}</legend>
              <div className="flex flex-wrap gap-1.5">
                {ALT_POZISYON[pozisyon].map((s) => (
                  <Cip key={s} secili={altlar.includes(s)} onClick={() => listeyiDegistir("sub", s)}>{d.subPosition[s]}</Cip>
                ))}
              </div>
            </fieldset>
          )}

          <fieldset className="grid grid-cols-2 gap-2">
            <legend className="col-span-2 mb-1 text-xs text-muted">{t("search.age")}</legend>
            <select aria-label={t("search.ageMinLabel")} value={params.get("age_min") ?? ""} onChange={(e) => ayarla("age_min", e.target.value)} className={secim}>
              <option value="">{t("search.ageMin")}</option>
              {yaslar.map((y) => <option key={y} value={y}>{y}</option>)}
            </select>
            <select aria-label={t("search.ageMaxLabel")} value={params.get("age_max") ?? ""} onChange={(e) => ayarla("age_max", e.target.value)} className={secim}>
              <option value="">{t("search.ageMax")}</option>
              {yaslar.map((y) => <option key={y} value={y}>{y}</option>)}
            </select>
          </fieldset>

          <label className="flex flex-col gap-1">
            <Etiket>{t("search.budget")}</Etiket>
            <select value={params.get("max_value") ?? ""} onChange={(e) => ayarla("max_value", e.target.value)} className={secim}>
              <option value="">{t("search.noLimit")}</option>
              {BUTCELER.map((b) => <option key={b} value={b}>{f.euro(b)}</option>)}
            </select>
          </label>

          <fieldset>
            <legend className="mb-1.5 text-xs text-muted">{t("discover.regions")}</legend>
            <div className="flex flex-wrap gap-1.5">
              {BOLGELER.map((b) => (
                <Cip key={b} secili={bolgeler.includes(b)} onClick={() => listeyiDegistir("regions", b)}>{d.region[b]}</Cip>
              ))}
            </div>
          </fieldset>

          <div className="grid grid-cols-2 gap-2">
            <label className="flex flex-col gap-1">
              <Etiket>{t("discover.foot")}</Etiket>
              <select value={params.get("foot") ?? ""} onChange={(e) => ayarla("foot", e.target.value)} className={secim}>
                <option value="">{t("discover.anyFoot")}</option>
                {["right", "left", "both"].map((k) => <option key={k} value={k}>{d.foot[k]}</option>)}
              </select>
            </label>
            <label className="flex flex-col gap-1">
              <Etiket>{t("discover.minMinutes")}</Etiket>
              <select value={params.get("min_minutes") ?? "450"} onChange={(e) => ayarla("min_minutes", e.target.value)} className={secim}>
                {DAKIKALAR.map((m) => <option key={m} value={m}>{f.sayi(m)}</option>)}
              </select>
            </label>
            <label className="flex flex-col gap-1">
              <Etiket>{t("discover.sortLabel")}</Etiket>
              <select value={params.get("sort") ?? ""} onChange={(e) => ayarla("sort", e.target.value || null)} className={secim}>
                <option value="">{t("discover.sort.default")}</option>
                {Object.keys(SIRALAMALAR).map((k) => <option key={k} value={k}>{t(`discover.sort.${k}`)}</option>)}
              </select>
            </label>
          </div>

          <label className="flex items-center gap-2 text-sm">
            <input type="checkbox" checked={params.get("injured") !== "1"} onChange={(e) => ayarla("injured", e.target.checked ? null : "1")}
                   className="size-4 accent-[var(--accent)]" />
            {t("discover.excludeInjured")}
          </label>

          <div className="flex flex-col gap-1">
            <Etiket>{t("discover.similarTo")}</Etiket>
            <BenzerSecici secili={params.get("similar_to") ? Number(params.get("similar_to")) : null}
                          onSec={(id) => ayarla("similar_to", id)} />
          </div>

          <fieldset className="border-t border-line pt-4">
            <legend className="mb-2 text-xs text-muted">{t("discover.weights")}</legend>
            {Object.keys(VARSAYILAN_AGIRLIK).map((k) => {
              const deger = params.get(`w_${k}`) ?? VARSAYILAN_AGIRLIK[k];
              return (
                <label key={k} className="mb-2 grid grid-cols-[minmax(0,1fr)_2.5rem] items-center gap-x-3 text-sm">
                  <span>{t(`discover.w_${k}`)}</span>
                  <span className="num text-right text-muted">{deger}</span>
                  <input type="range" min="0" max="100" step="5" value={deger}
                         onChange={(e) => ayarla(`w_${k}`, e.target.value)}
                         className="col-span-2 accent-[var(--accent)]" />
                </label>
              );
            })}
            <button type="button" className="text-xs text-muted underline-offset-4 hover:text-text hover:underline"
                    onClick={() => { const y = new URLSearchParams(params); Object.keys(VARSAYILAN_AGIRLIK).forEach((k) => y.delete(`w_${k}`)); setParams(y, { replace: true }); }}>
              {t("discover.resetWeights")}
            </button>
          </fieldset>

          <button type="submit" className="h-10 w-full rounded-sm bg-accent font-medium text-accent-ink hover:brightness-110">
            {t("discover.search")}
          </button>
        </form>

        <section ref={sonucAlani} aria-live="polite" className="scroll-mt-4">
          {gonderilen === null && <Empty>{t("discover.start")}</Empty>}
          {sonuc.isFetching && <Loading rows={6} />}
          {sonuc.isError && (sonuc.error.status === 404
            ? <Empty>{t("discover.noSimilarProfile")}</Empty>
            : <ErrorBox error={sonuc.error} onRetry={() => sonuc.refetch()} />)}
          {sonuc.data && !sonuc.isFetching && (sonuc.data.players.length === 0
            ? <Empty>{t("discover.empty")}</Empty>
            : (
              <>
                <p className="mb-1 text-sm text-muted">
                  {t("discover.results", { count: sonuc.data.total, n: f.sayi(sonuc.data.total), shown: sonuc.data.players.length })}
                </p>
                {SIRALAMALAR[gonderilenSira] && <p className="mb-1 text-xs text-muted">{t("discover.runningNote")}</p>}
                <ol>{sonuc.data.players.map((o, i) => <Sonuc key={o.player_id} o={o} sira={i + 1} sirala={SIRALAMALAR[gonderilenSira] ? gonderilenSira : null} />)}</ol>
              </>
            ))}
        </section>
      </div>
    </div>
  );
}
