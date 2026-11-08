import { useQuery } from "@tanstack/react-query";
import clsx from "clsx";
import { useRef, useState } from "react";
import { useTranslation } from "react-i18next";

import { api } from "../api/client";
import { HeatMap } from "../components/pitch";
import { Empty, ErrorBox, Loading, Panel } from "../components/ui";
import { useDomain, useFormat } from "../i18n";
import { EN_BUYUK, fizikselMetin } from "../lib/macVerisi";
import { yuzdelikTonu } from "../lib/oyunStili";

const TON_RENGI = { high: "var(--accent)", mid: "var(--muted)", low: "var(--warn)" };
const DONEMLER = ["season", "last5"];

function Donemler({ secili, secenekler, onSec }) {
  const { t } = useTranslation();
  const dugmeler = useRef({});

  function tus(e, i) {
    const yon = { ArrowRight: 1, ArrowDown: 1, ArrowLeft: -1, ArrowUp: -1 }[e.key];
    if (!yon) return;
    e.preventDefault();
    const sonraki = secenekler[(i + yon + secenekler.length) % secenekler.length];
    onSec(sonraki);
    dugmeler.current[sonraki]?.focus();
  }

  return (
    <div role="tablist" aria-label={t("player.matchProfile.tabsLabel")} className="inline-flex rounded-sm border border-line">
      {secenekler.map((d, i) => (
        <button
          key={d}
          ref={(el) => { dugmeler.current[d] = el; }}
          type="button"
          role="tab"
          id={`isi-sekme-${d}`}
          aria-selected={secili === d}
          aria-controls="isi-panel"
          tabIndex={secili === d ? 0 : -1}
          onClick={() => onSec(d)}
          onKeyDown={(e) => tus(e, i)}
          className={clsx(
            "px-3 py-1.5 text-sm transition-colors",
            secili === d ? "bg-accent text-accent-ink" : "text-muted hover:text-text",
          )}
        >
          {t(`player.matchProfile.${d}`)}
        </button>
      ))}
    </div>
  );
}

function IsiHaritasi({ veri }) {
  const { t } = useTranslation();
  const mevcut = DONEMLER.filter((d) => veri.heatmap?.[d]);
  const [donem, setDonem] = useState("season");

  if (!veri.heatmap) return <Empty>{t("player.matchProfile.noHeatmap")}</Empty>;

  const secili = mevcut.includes(donem) ? donem : mevcut[0];
  const h = veri.heatmap[secili];
  const ad = t(`player.matchProfile.${secili}`);

  return (
    <div className="space-y-3">
      {mevcut.length > 1 && <Donemler secili={secili} secenekler={mevcut} onSec={setDonem} />}
      <div id="isi-panel" role={mevcut.length > 1 ? "tabpanel" : undefined}
           aria-labelledby={mevcut.length > 1 ? `isi-sekme-${secili}` : undefined}>
        <HeatMap grid={h.grid} cols={h.cols} rows={h.rows} avg={h.avg} period={ad} count={h.matches}
                 className="mx-auto w-full max-w-[18rem]" />
      </div>
      <p className="text-xs text-muted">
        {t("player.matchProfile.matchesNote", { count: h.matches })} · {t("player.matchProfile.attackUp")}
        {h.avg && <> · <span aria-hidden className="inline-block size-2 rounded-full bg-text align-baseline" /> {t("player.matchProfile.avgPosition")}</>}
      </p>
    </div>
  );
}

function Satir({ s }) {
  const { t } = useTranslation();
  const f = useFormat();
  const ton = yuzdelikTonu(s.percentile);
  const etiket = t(`player.matchProfile.stat.${s.key}`);
  const fiziksel = fizikselMetin(s.key, s, f, t);

  return (
    <li className="grid grid-cols-[minmax(0,1fr)_auto] items-baseline gap-x-3 py-1.5">
      <span className="truncate text-sm" title={etiket}>{etiket}</span>
      <span className="num text-sm">
        {fiziksel ?? f.ondalik(s.p90, 2)}
        {!EN_BUYUK.has(s.key) && <span className="ml-1 text-xs text-muted">/{t("player.matchProfile.per90")}</span>}
        {s.pct != null && <span className="ml-2 text-xs text-muted">{t("player.matchProfile.accuracy", { pct: Math.round(s.pct) })}</span>}
      </span>
      {ton && (
        <div className="col-span-2 mt-1 grid grid-cols-[minmax(0,1fr)_2rem] items-center gap-2">
          <div className="h-1.5 rounded-full bg-panel-2" aria-hidden>
            <div className="h-full rounded-full" style={{ width: `${Math.max(2, s.percentile)}%`, background: TON_RENGI[ton] }} />
          </div>
          <span className="num text-right text-xs text-muted">{s.percentile}</span>
          <span className="sr-only">{t("player.percentile", { value: s.percentile })}</span>
        </div>
      )}
    </li>
  );
}

function Istatistikler({ veri }) {
  const { t } = useTranslation();
  const yuzdelikVar = veri.groups.some((g) => g.stats.some((s) => s.percentile != null));

  return (
    <div className="space-y-4">
      <p className="text-xs text-muted">
        {yuzdelikVar
          ? t("player.matchProfile.peersNote", { count: veri.peer_count, min: veri.min_minutes })
          : veri.minutes < veri.min_minutes
            ? t("player.matchProfile.minMinutesNote", { min: veri.min_minutes })
            : t("player.matchProfile.noPeers")}
      </p>
      {veri.groups.map((g) => (
        <section key={g.key}>
          <h3 className="font-display text-sm font-semibold tracking-wide text-muted">{t(`player.matchProfile.group.${g.key}`)}</h3>
          <ul className="divide-y divide-line/50">
            {g.stats.map((s) => <Satir key={s.key} s={s} />)}
          </ul>
          {g.key === "physical" && <p className="mt-1 text-xs text-muted">{t("physical.sourceNote")}</p>}
        </section>
      ))}
    </div>
  );
}

export default function OyunBolumu({ playerId }) {
  const { t } = useTranslation();
  const sorgu = useQuery({
    queryKey: ["player", playerId, "match-profile"],
    queryFn: ({ signal }) => api.playerMatchProfile(playerId, { signal }),
  });
  const d = useDomain();
  const veri = sorgu.data;
  const yok = veri && !veri.coverage.stats && !veri.coverage.heatmap;

  if (sorgu.isPending) return <Panel title={t("player.matchProfile.statsTitle")}><Loading rows={3} /></Panel>;
  if (sorgu.isError) return <Panel title={t("player.matchProfile.statsTitle")}><ErrorBox error={sorgu.error} onRetry={() => sorgu.refetch()} /></Panel>;
  if (yok) return <Panel title={t("player.matchProfile.statsTitle")}><Empty>{t("player.matchProfile.noStats")}</Empty></Panel>;

  return (
    <>
      <Panel title={t("player.matchProfile.heatTitle")}>
        <IsiHaritasi veri={veri} />
      </Panel>
      <Panel title={t("player.matchProfile.statsTitle")}>
        <p className="mb-3 text-xs text-muted">
          {veri.season_label} · {d.competitionName(veri.competition, veri.competition_name)}
          {!veri.current && <span className="mt-1 block text-warn">{t("player.matchProfile.previousSeason")}</span>}
        </p>
        {veri.coverage.stats ? <Istatistikler veri={veri} /> : <Empty>{t("player.matchProfile.noStats")}</Empty>}
      </Panel>
    </>
  );
}
