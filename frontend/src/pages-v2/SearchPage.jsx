import { keepPreviousData, useQuery } from "@tanstack/react-query";
import clsx from "clsx";
import { Search, X } from "lucide-react";
import { useEffect, useMemo, useState } from "react";
import { useTranslation } from "react-i18next";
import { Link, useNavigate, useSearchParams } from "react-router";

import { api } from "../api/client";
import { DataLevel, Empty, ErrorBox, Loading } from "../components/ui";
import { useDomain, useFormat } from "../i18n";
import { useDebounced } from "../lib/useDebounced";

const SAYFA = 25;
const BUTCELER = [500_000, 1_000_000, 2_000_000, 5_000_000, 10_000_000, 25_000_000];
const FILTRELER = ["position", "competition", "age_min", "age_max", "max_value"];
const BOLGE_SIRASI = ["turkey", "top5", "europe2", "balkans", "south_america"];

function Secim({ label, value, onChange, children }) {
  return (
    <label className="flex min-w-0 flex-col gap-1 text-xs text-muted">
      {label}
      <select
        value={value}
        onChange={(e) => onChange(e.target.value)}
        className="h-9 min-w-0 rounded-sm border border-line bg-panel px-2 text-sm text-text hover:border-line-strong"
      >
        {children}
      </select>
    </label>
  );
}

function YasAraligi({ min, max, onChange }) {
  const { t } = useTranslation();
  const yaslar = Array.from({ length: 27 }, (_, i) => 16 + i);
  const sinif = "h-9 rounded-sm border border-line bg-panel px-2 text-sm text-text";

  return (
    <fieldset className="flex min-w-0 flex-col gap-1 text-xs text-muted">
      <legend className="mb-1">{t("search.age")}</legend>
      <div className="flex items-center gap-1">
        <select aria-label={t("search.ageMinLabel")} value={min} onChange={(e) => onChange("age_min", e.target.value)} className={sinif}>
          <option value="">{t("search.ageMin")}</option>
          {yaslar.map((y) => <option key={y} value={y}>{y}</option>)}
        </select>
        <span aria-hidden>–</span>
        <select aria-label={t("search.ageMaxLabel")} value={max} onChange={(e) => onChange("age_max", e.target.value)} className={sinif}>
          <option value="">{t("search.ageMax")}</option>
          {yaslar.map((y) => <option key={y} value={y}>{y}</option>)}
        </select>
      </div>
    </fieldset>
  );
}

export default function SearchPage() {
  const { t } = useTranslation();
  const f = useFormat();
  const d = useDomain();
  const [params, setParams] = useSearchParams();
  const navigate = useNavigate();
  const [metin, setMetin] = useState(params.get("q") ?? "");
  const aranan = useDebounced(metin.trim(), 300);
  const offset = Number(params.get("offset") ?? 0);

  // Arama kutusu değişince adres çubuğunu güncelle (sayfa başa döner)
  useEffect(() => {
    const mevcut = params.get("q") ?? "";
    if (aranan === mevcut) return;

    const yeni = new URLSearchParams(params);
    aranan.length >= 2 ? yeni.set("q", aranan) : yeni.delete("q");
    yeni.delete("offset");
    setParams(yeni, { replace: true });
  }, [aranan]); // eslint-disable-line react-hooks/exhaustive-deps

  function filtre(anahtar, deger) {
    const yeni = new URLSearchParams(params);
    deger ? yeni.set(anahtar, deger) : yeni.delete(anahtar);
    yeni.delete("offset");
    setParams(yeni);
  }

  function sayfaya(yeniOffset) {
    const yeni = new URLSearchParams(params);
    yeniOffset > 0 ? yeni.set("offset", String(yeniOffset)) : yeni.delete("offset");
    setParams(yeni);
  }

  function temizle() {
    setMetin("");
    // Dil/tema gibi arama dışı ayarlar korunur
    const yeni = new URLSearchParams();
    for (const k of ["dil", "tema"]) if (params.get(k)) yeni.set(k, params.get(k));
    setParams(yeni);
  }

  const sorgu = useMemo(() => {
    const s = { limit: SAYFA, offset };
    const q = params.get("q");
    if (q && q.length >= 2) s.q = q;
    for (const k of FILTRELER) if (params.get(k)) s[k] = params.get(k);
    return s;
  }, [params, offset]);

  const ligler = useQuery({ queryKey: ["competitions"], queryFn: ({ signal }) => api.competitions({ signal }) });
  const sonuc = useQuery({
    queryKey: ["players", "search", sorgu],
    queryFn: ({ signal }) => api.searchPlayers(sorgu, { signal }),
    placeholderData: keepPreviousData,
  });

  const ligListesi = ligler.data?.competitions ?? [];
  const toplamAktif = ligListesi.reduce((top, l) => top + (l.active_players || 0), 0);
  const gruplar = BOLGE_SIRASI.map((b) => [d.region[b], ligListesi.filter((l) => l.region === b)]);
  const filtreVar = FILTRELER.some((k) => params.get(k)) || params.get("q");
  const oyuncular = sonuc.data?.players ?? [];
  const toplam = sonuc.data?.total ?? 0;

  return (
    <div className="mx-auto max-w-6xl">
      <header className="mb-6">
        <h1 className="font-display text-4xl font-bold tracking-wide sm:text-5xl">{t("search.title")}</h1>
        <p className="mt-1 text-muted">
          {ligler.isSuccess
            ? t("search.subtitle", { players: f.sayi(toplamAktif), leagues: ligListesi.filter((l) => l.active_players).length })
            : t("search.loadingLeagues")}
        </p>
      </header>

      <div role="search" className="mb-4">
        <label htmlFor="arama" className="sr-only">{t("search.nameLabel")}</label>
        <div className="relative">
          <Search className="pointer-events-none absolute left-3 top-1/2 size-5 -translate-y-1/2 text-muted" aria-hidden />
          <input
            id="arama"
            type="search"
            value={metin}
            onChange={(e) => setMetin(e.target.value)}
            placeholder={t("search.placeholder")}
            autoComplete="off"
            className="h-12 w-full rounded-sm border border-line-strong bg-panel pl-11 pr-4 text-lg placeholder:text-muted/70 focus:border-accent focus:outline-none"
          />
        </div>
      </div>

      <div className="mb-6 grid grid-cols-2 gap-3 sm:grid-cols-[repeat(4,minmax(0,1fr))_auto] sm:items-end">
        <Secim label={t("search.position")} value={params.get("position") ?? ""} onChange={(v) => filtre("position", v)}>
          <option value="">{t("search.all")}</option>
          {Object.entries(d.position).map(([k, ad]) => <option key={k} value={k}>{ad}</option>)}
        </Secim>

        <Secim label={t("search.league")} value={params.get("competition") ?? ""} onChange={(v) => filtre("competition", v)}>
          <option value="">{t("search.all")}</option>
          {gruplar.map(([ad, liste]) => liste.length > 0 && (
            <optgroup key={ad} label={ad}>
              {liste.map((l) => (
                <option key={l.key} value={l.key} disabled={!l.active_players}>
                  {l.name} ({f.ulke(l.country)}){l.active_players ? "" : t("search.waiting")}
                </option>
              ))}
            </optgroup>
          ))}
        </Secim>

        <YasAraligi min={params.get("age_min") ?? ""} max={params.get("age_max") ?? ""} onChange={filtre} />

        <Secim label={t("search.budget")} value={params.get("max_value") ?? ""} onChange={(v) => filtre("max_value", v)}>
          <option value="">{t("search.noLimit")}</option>
          {BUTCELER.map((b) => <option key={b} value={b}>{f.euro(b)}</option>)}
        </Secim>

        {filtreVar && (
          <button
            type="button"
            onClick={temizle}
            className="col-span-2 inline-flex h-9 items-center justify-center gap-1.5 rounded-sm px-3 text-sm text-muted hover:bg-panel-2 hover:text-text sm:col-span-1"
          >
            <X className="size-4" aria-hidden /> {t("search.clear")}
          </button>
        )}
      </div>

      {sonuc.isError && <ErrorBox error={sonuc.error} onRetry={() => sonuc.refetch()} />}
      {sonuc.isPending && <Loading rows={8} />}
      {sonuc.isSuccess && oyuncular.length === 0 && <Empty>{t("search.empty")}</Empty>}

      {oyuncular.length > 0 && (
        <>
          <p className="mb-2 text-sm text-muted" aria-live="polite">
            {t(params.get("q") ? "search.countSimilarity" : "search.countValue", { count: toplam, n: f.sayi(toplam) })}
          </p>

          <div className={clsx("overflow-x-auto transition-opacity", sonuc.isPlaceholderData && "opacity-60")}>
            <table className="w-full border-collapse text-left text-[15px]">
              <thead>
                <tr className="border-b border-line-strong text-xs text-muted">
                  <th scope="col" className="py-2 pr-3 font-medium">{t("search.colPlayer")}</th>
                  <th scope="col" className="hidden py-2 pr-3 font-medium md:table-cell">{t("search.colClub")}</th>
                  <th scope="col" className="py-2 pr-3 text-right font-medium">{t("search.colAge")}</th>
                  <th scope="col" className="hidden py-2 pr-3 font-medium sm:table-cell">{t("search.colPosition")}</th>
                  <th scope="col" className="py-2 pr-3 text-right font-medium">{t("search.colValue")}</th>
                  <th scope="col" className="hidden py-2 font-medium lg:table-cell">{t("search.colContract")}</th>
                </tr>
              </thead>
              <tbody>
                {oyuncular.map((o) => (
                  <tr key={o.id} onClick={() => navigate(`/oyuncular/${o.id}`)} className="cursor-pointer border-b border-line hover:bg-panel">
                    <td className="py-2.5 pr-3">
                      <Link to={`/oyuncular/${o.id}`} className="font-medium hover:text-accent" onClick={(e) => e.stopPropagation()}>
                        {o.name}
                      </Link>
                      <div className="text-xs text-muted">
                        <span className="md:hidden">{o.club ?? t("search.noClub")}, </span>
                        {f.ulke(o.nationality)}
                      </div>
                    </td>
                    <td className="hidden py-2.5 pr-3 md:table-cell">
                      <div className="flex items-center gap-2">
                        <DataLevel level={o.data_level} />
                        <div>
                          <div>{o.club ?? "—"}</div>
                          <div className="text-xs text-muted">{o.competition ?? ""}</div>
                        </div>
                      </div>
                    </td>
                    <td className="num py-2.5 pr-3 text-right text-base">{o.age ?? "—"}</td>
                    <td className="hidden py-2.5 pr-3 sm:table-cell">{d.positionName(o)}</td>
                    <td className="num py-2.5 pr-3 text-right text-base">{f.euro(o.market_value_eur)}</td>
                    <td className="hidden py-2.5 text-sm text-muted lg:table-cell">{f.tarih(o.contract_until)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>

          {toplam > SAYFA && (
            <nav aria-label={t("search.pages")} className="mt-4 flex items-center justify-between text-sm">
              <button type="button" disabled={offset === 0} onClick={() => sayfaya(Math.max(0, offset - SAYFA))}
                      className="rounded-sm border border-line px-3 py-1.5 disabled:opacity-40">
                {t("search.prev")}
              </button>
              <span className="num text-muted">
                {offset + 1}–{Math.min(offset + SAYFA, toplam)} / {f.sayi(toplam)}
              </span>
              <button type="button" disabled={offset + SAYFA >= toplam} onClick={() => sayfaya(offset + SAYFA)}
                      className="rounded-sm border border-line px-3 py-1.5 disabled:opacity-40">
                {t("search.next")}
              </button>
            </nav>
          )}
        </>
      )}
    </div>
  );
}
