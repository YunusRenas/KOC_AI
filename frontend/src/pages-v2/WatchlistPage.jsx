import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import clsx from "clsx";
import { Columns3, Pencil, Trash2 } from "lucide-react";
import { useState } from "react";
import { useTranslation } from "react-i18next";
import { Link, useNavigate } from "react-router";

import { api } from "../api/client";
import { DataLevel, Empty, ErrorBox, Loading } from "../components/ui";
import { useDomain, useFormat } from "../i18n";

const EN_FAZLA_KARSILASTIRMA = 4;
const OLUMSUZ = new Set(["injured", "contract_ending", "inactive", "value_down"]);

function Uyari({ u }) {
  const { t } = useTranslation();
  const f = useFormat();
  const anahtar = u.key === "injured" && !u.until ? "injured_noDate" : u.key;
  const metin = t(`watch.alert.${anahtar}`, {
    date: u.until ? f.tarih(u.until) : null,
    days: u.days,
    pct: u.pct != null ? Math.abs(u.pct) : null,
  });

  return (
    <li className={clsx("rounded-sm px-2 py-0.5 text-xs",
                        OLUMSUZ.has(u.key) ? "bg-warn-soft text-warn" : "bg-accent-soft text-text")}>
      {metin}
    </li>
  );
}

function NotAlani({ o }) {
  const { t } = useTranslation();
  const qc = useQueryClient();
  const [duzenle, setDuzenle] = useState(false);
  const [metin, setMetin] = useState(o.note ?? "");
  const kaydet = useMutation({
    mutationFn: (not) => api.watchlistSave(o.id, not),
    onSuccess: () => { setDuzenle(false); qc.invalidateQueries({ queryKey: ["watchlist"] }); },
  });

  if (!duzenle) {
    return (
      <button type="button" onClick={() => { setMetin(o.note ?? ""); setDuzenle(true); }}
              className="mt-1 inline-flex max-w-full items-start gap-1.5 text-left text-sm text-muted hover:text-text">
        <Pencil className="mt-0.5 size-3.5 shrink-0" aria-hidden />
        <span className={clsx("min-w-0", o.note ? "text-text" : "italic")}>{o.note || t("watch.addNote")}</span>
      </button>
    );
  }

  return (
    <form className="mt-1 flex gap-2" onSubmit={(e) => { e.preventDefault(); kaydet.mutate(metin.trim() || null); }}>
      <input
        autoFocus
        value={metin}
        maxLength={500}
        onChange={(e) => setMetin(e.target.value)}
        onKeyDown={(e) => e.key === "Escape" && setDuzenle(false)}
        aria-label={t("watch.noteLabel", { name: o.name })}
        className="h-8 min-w-0 flex-1 rounded-sm border border-line bg-panel px-2 text-sm focus:border-accent focus:outline-none"
      />
      <button type="submit" disabled={kaydet.isPending}
              className="h-8 rounded-sm bg-accent px-3 text-sm font-medium text-accent-ink hover:brightness-110">
        {t("watch.save")}
      </button>
    </form>
  );
}

// Oyuncu veriden kalktı (ad/kulüp yok): sayfaya bağlantı verilmez, yalnız listeden çıkarılabilir
function KayipSatir({ o }) {
  const { t } = useTranslation();
  const qc = useQueryClient();
  const cikar = useMutation({
    mutationFn: () => api.watchlistRemove(o.id),
    onSuccess: () => qc.invalidateQueries({ queryKey: ["watchlist"] }),
  });

  return (
    <li className="flex items-center justify-between gap-3 border-b border-line py-4">
      <div className="min-w-0">
        <p className="italic text-muted">{t("watch.missing")}</p>
        {o.note && <p className="mt-1 break-words text-sm">{o.note}</p>}
      </div>
      <button type="button" onClick={() => cikar.mutate()} disabled={cikar.isPending}
              aria-label={t("watch.remove")} title={t("watch.remove")}
              className="inline-flex size-8 shrink-0 items-center justify-center rounded-sm border border-line text-muted hover:border-danger hover:text-danger">
        <Trash2 className="size-4" aria-hidden />
      </button>
    </li>
  );
}

function Satir({ o, secili, onSec, secimDolu }) {
  const { t } = useTranslation();
  const f = useFormat();
  const d = useDomain();
  const qc = useQueryClient();
  const cikar = useMutation({
    mutationFn: () => api.watchlistRemove(o.id),
    onSuccess: () => qc.invalidateQueries({ queryKey: ["watchlist"] }),
  });

  return (
    <li className="grid grid-cols-[1.5rem_minmax(0,1fr)] gap-x-3 gap-y-2 border-b border-line py-4 sm:grid-cols-[1.5rem_minmax(0,1fr)_12rem_2.5rem]">
      <input type="checkbox" checked={secili} disabled={!secili && secimDolu} onChange={onSec}
             aria-label={t("watch.selectForCompare", { name: o.name })}
             className="mt-1.5 size-4 accent-[var(--accent)]" />

      <div className="min-w-0">
        <div className="flex flex-wrap items-baseline gap-x-3">
          <Link to={`/oyuncular/${o.id}`} className="font-display text-xl font-semibold tracking-wide hover:text-accent">{o.name}</Link>
          <span className="text-sm text-muted">{o.age}, {d.positionName(o)}</span>
        </div>
        <p className="mt-0.5 flex flex-wrap items-center gap-2 text-sm text-muted">
          <DataLevel level={o.data_level} />
          <span className="text-text">{o.club ?? t("player.clubless")}</span>
          {o.competition && <span>{o.competition}</span>}
        </p>
        {o.alerts.length > 0 && <ul className="mt-2 flex flex-wrap gap-1.5">{o.alerts.map((u) => <Uyari key={u.key} u={u} />)}</ul>}
        <NotAlani o={o} />
      </div>

      <dl className="col-start-2 grid grid-cols-3 gap-3 text-sm sm:col-start-auto sm:grid-cols-1 sm:gap-1 sm:text-right">
        <div>
          <dt className="text-xs text-muted">{t("player.marketValueShort")}</dt>
          <dd className="num">{f.euro(o.market_value_eur)}</dd>
        </div>
        <div>
          <dt className="text-xs text-muted">{t("player.fairValue")}</dt>
          <dd className="num">{o.fair_value_eur && o.confidence !== "low" ? f.euro(o.fair_value_eur) : "—"}</dd>
        </div>
        <div>
          <dt className="text-xs text-muted">{t("watch.risk12")}</dt>
          <dd className="num">{f.olasilik(o.p_injury_365)}</dd>
        </div>
      </dl>

      <button type="button" onClick={() => cikar.mutate()} disabled={cikar.isPending}
              aria-label={t("watch.removeNamed", { name: o.name })} title={t("watch.remove")}
              className="col-start-2 inline-flex size-8 items-center justify-center rounded-sm border border-line text-muted hover:border-danger hover:text-danger sm:col-start-auto sm:justify-self-end">
        <Trash2 className="size-4" aria-hidden />
      </button>
    </li>
  );
}

export default function WatchlistPage() {
  const { t } = useTranslation();
  const navigate = useNavigate();
  const liste = useQuery({ queryKey: ["watchlist", "full"], queryFn: ({ signal }) => api.watchlist({ signal }) });
  const [secilen, setSecilen] = useState([]);

  const oyuncular = liste.data?.players ?? [];
  const mevcut = secilen.filter((id) => oyuncular.some((o) => o.id === id));
  const uyarili = oyuncular.filter((o) => o.alerts.some((u) => OLUMSUZ.has(u.key))).length;

  function sec(id) {
    setSecilen((s) => (s.includes(id) ? s.filter((x) => x !== id) : [...s, id].slice(-EN_FAZLA_KARSILASTIRMA)));
  }

  return (
    <div className="mx-auto max-w-5xl">
      <header className="mb-6 flex flex-wrap items-end justify-between gap-4">
        <div>
          <h1 className="font-display text-4xl font-bold tracking-wide sm:text-5xl">{t("watch.title")}</h1>
          {liste.data && (
            <p className="mt-1 text-muted">
              {t("watch.count", { count: oyuncular.length })}
              {uyarili > 0 && <span className="text-warn">{t("watch.alertCount", { count: uyarili })}</span>}
            </p>
          )}
        </div>
        {oyuncular.filter((o) => !o.missing).length > 1 && (
          <button type="button" disabled={mevcut.length < 2}
                  onClick={() => navigate(`/karsilastir?ids=${mevcut.join(",")}`)}
                  className="inline-flex h-10 items-center gap-2 rounded-sm bg-accent px-4 font-medium text-accent-ink hover:brightness-110 disabled:cursor-not-allowed disabled:bg-panel-2 disabled:text-muted">
            <Columns3 className="size-4" aria-hidden />
            {mevcut.length < 2 ? t("watch.pickToCompare") : t("watch.compareN", { count: mevcut.length })}
          </button>
        )}
      </header>

      {liste.isPending && <Loading rows={5} />}
      {liste.isError && <ErrorBox error={liste.error} onRetry={() => liste.refetch()} />}
      {liste.data && (oyuncular.length === 0
        ? <Empty>{t("watch.empty")}</Empty>
        : (
          <ol>
            {oyuncular.map((o) => (o.missing
              ? <KayipSatir key={o.id} o={o} />
              : (
                <Satir key={o.id} o={o} secili={mevcut.includes(o.id)} onSec={() => sec(o.id)}
                       secimDolu={mevcut.length >= EN_FAZLA_KARSILASTIRMA} />
              )))}
          </ol>
        ))}
    </div>
  );
}
