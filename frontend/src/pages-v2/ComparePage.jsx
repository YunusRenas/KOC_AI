import { useQueries } from "@tanstack/react-query";
import clsx from "clsx";
import { HeartPulse, X } from "lucide-react";
import { useTranslation } from "react-i18next";
import { Link, useSearchParams } from "react-router";

import { api } from "../api/client";
import { PlayerPicker } from "../components/picker";
import { DataLevel, Empty, ErrorBox } from "../components/ui";
import { WatchButton } from "../components/watch";
import { useDomain, useFormat } from "../i18n";
import { POZISYON_ISTATISTIKLERI, yuzde } from "../lib/stats";

const EN_FAZLA = 4;
// Düşük olanın iyi olduğu istatistikler
const TERS = new Set(["dribbled_past", "goals_conceded", "dispossessed", "fouls"]);

function kimlikler(params) {
  return [...new Set((params.get("ids") ?? "").split(",").map(Number).filter((x) => Number.isInteger(x) && x > 0))]
    .slice(0, EN_FAZLA);
}

// Satırdaki en iyi değer(ler)in sırası; tek oyuncu ya da eşit değerlerde vurgu yok
function enIyiler(degerler, yuksekIyi = true) {
  const sayilar = degerler.filter((x) => x != null);
  if (sayilar.length < 2) return new Set();
  const hedef = yuksekIyi ? Math.max(...sayilar) : Math.min(...sayilar);
  if (sayilar.every((x) => x === hedef)) return new Set();
  return new Set(degerler.map((x, i) => (x === hedef ? i : null)).filter((i) => i !== null));
}

function Bolum({ baslik, sutun }) {
  return (
    <tr>
      <th scope="colgroup" colSpan={sutun + 1}
          className="pb-2 pt-6 text-left font-display text-base font-semibold tracking-wide">
        {baslik}
      </th>
    </tr>
  );
}

function Satir({ etiket, hucreler, enIyi = new Set() }) {
  return (
    <tr className="border-b border-line align-top">
      <th scope="row" className="py-2 pr-4 text-left text-xs font-normal text-muted">{etiket}</th>
      {hucreler.map((h, i) => (
        <td key={i} className={clsx("num py-2 pr-4", enIyi.has(i) && "font-semibold text-accent")}>{h ?? "—"}</td>
      ))}
    </tr>
  );
}

function DilimCubugu({ pct, per90, value, birim, enIyi }) {
  const f = useFormat();

  if (pct == null) return "—";

  return (
    <div>
      <div className="flex items-baseline justify-between gap-2">
        <span>{birim === "%" ? f.yuzde(value) : f.ondalik(per90 ?? value, 2)}</span>
        <span className={clsx("text-xs", enIyi ? "text-accent" : "text-muted")}>{Math.round(pct)}</span>
      </div>
      <div className="mt-1 h-1 rounded-full bg-panel-2" aria-hidden>
        <div className={clsx("h-full rounded-full", enIyi ? "bg-accent" : "bg-line-strong")} style={{ width: `${pct}%` }} />
      </div>
    </div>
  );
}

function Tablo({ oyuncular, cikar }) {
  const { t } = useTranslation();
  const f = useFormat();
  const d = useDomain();
  const n = oyuncular.length;
  const s = (p, k) => p.current_season?.stats?.[k];

  const pozisyonlar = [...new Set(oyuncular.map((p) => p.position ?? "Attack"))];
  const istatistikler = [...new Set(pozisyonlar.flatMap((p) => POZISYON_ISTATISTIKLERI[p] ?? []))]
    .filter((k) => oyuncular.some((p) => s(p, k)?.pct90 != null || s(p, k)?.pct != null));
  const deger = oyuncular.map((p) => (p.valuation && p.valuation.confidence !== "low" ? p.valuation : null));
  const risk = oyuncular.map((p) => p.injury_risk?.p_injury_365 ?? null);
  const reyting = oyuncular.map((p) => s(p, "rating")?.value ?? null);
  const gol = oyuncular.map((p) => (p.current_season ? s(p, "goals")?.value ?? 0 : null));
  const asist = oyuncular.map((p) => (p.current_season ? s(p, "assists")?.value ?? 0 : null));
  const farkliLig = new Set(oyuncular.map((p) => p.competition_key)).size > 1;

  return (
    <div className="overflow-x-auto">
      <table className="w-full min-w-[34rem] table-fixed text-sm">
        <colgroup>
          <col className="w-24 sm:w-36" />
          {oyuncular.map((p) => <col key={p.id} />)}
        </colgroup>
        <thead>
          <tr className="border-b border-line-strong align-top">
            <td />
            {oyuncular.map((p) => (
              <th key={p.id} scope="col" className="pb-3 pr-4 text-left font-normal">
                <div className="flex items-start justify-between gap-2">
                  <Link to={`/oyuncular/${p.id}`} className="font-display text-xl font-semibold leading-tight tracking-wide hover:text-accent">
                    {p.name}
                  </Link>
                  <button type="button" onClick={() => cikar(p.id)} aria-label={t("compare.removeNamed", { name: p.name })}
                          title={t("compare.remove")} className="shrink-0 text-muted hover:text-text">
                    <X className="size-4" aria-hidden />
                  </button>
                </div>
                <p className="mt-1 flex items-center gap-1.5 text-xs text-muted">
                  <DataLevel level={p.data_level} />
                  <span className="truncate">{p.club ?? t("player.clubless")}</span>
                </p>
                {p.current_injury && (
                  <p className="mt-1 flex items-center gap-1 text-xs text-warn">
                    <HeartPulse className="size-3.5 shrink-0" aria-hidden />
                    <span className="truncate" title={p.current_injury.injury_raw}>{t("compare.injured")}</span>
                  </p>
                )}
                <WatchButton id={p.id} compact className="mt-2" />
              </th>
            ))}
          </tr>
        </thead>
        <tbody>
          <Bolum baslik={t("compare.profile")} sutun={n} />
          <Satir etiket={t("player.age")} hucreler={oyuncular.map((p) => p.age)} />
          <Satir etiket={t("player.position")} hucreler={oyuncular.map((p) => <span className="font-sans">{d.positionName(p)}</span>)} />
          <Satir etiket={t("player.roleTitle")}
                 hucreler={oyuncular.map((p) => p.role && <span className="font-sans text-xs">{d.roleName(p.role.position_group, p.role.role)}</span>)} />
          <Satir etiket={t("compare.league")} hucreler={oyuncular.map((p) => p.competition && <span className="font-sans">{p.competition}</span>)} />
          <Satir etiket={t("player.marketValue")} hucreler={oyuncular.map((p) => f.euro(p.market_value_eur))} />
          <Satir etiket={t("player.contract")} hucreler={oyuncular.map((p) => p.contract_until && new Date(p.contract_until).getFullYear())} />
          <Satir etiket={t("player.foot")} hucreler={oyuncular.map((p) => <span className="font-sans">{d.footName(p.foot)}</span>)} />
          <Satir etiket={t("player.height")} hucreler={oyuncular.map((p) => p.height_cm && t("player.heightValue", { cm: p.height_cm }))} />

          <Bolum baslik={t("compare.models")} sutun={n} />
          <Satir etiket={t("player.fairValue")} hucreler={deger.map((v) => v && f.euro(v.fair_value_eur))} />
          <Satir etiket={t("compare.valueRatio")}
                 hucreler={deger.map((v) => v?.ratio != null && `×${f.ondalik(Math.min(v.ratio, 3), 1)}${v.ratio > 3 ? "+" : ""}`)}
                 enIyi={enIyiler(deger.map((v) => v?.ratio ?? null))} />
          {oyuncular.some((p) => p.potential) && (
            <Satir etiket={t("player.in2years")} hucreler={oyuncular.map((p) => p.potential && f.euro(p.potential.value_2y_eur))} />
          )}
          <Satir etiket={t("watch.risk12")}
                 hucreler={risk.map((r) => r != null && f.yuzde(r * 100))}
                 enIyi={enIyiler(risk, false)} />

          <Bolum baslik={t("compare.season")} sutun={n} />
          <Satir etiket={t("compare.seasonLabel")} hucreler={oyuncular.map((p) => p.current_season?.season)} />
          <Satir etiket={t("player.minutes")} hucreler={oyuncular.map((p) => p.current_season && f.sayi(p.current_season.minutes))} />
          <Satir etiket={t("player.goals")} hucreler={gol} enIyi={enIyiler(gol)} />
          <Satir etiket={t("player.assists")} hucreler={asist} enIyi={enIyiler(asist)} />
          <Satir etiket={t("player.rating")} hucreler={reyting.map((r) => r && f.ondalik(r, 2))} enIyi={enIyiler(reyting)} />

          {istatistikler.length > 0 && (
            <>
              <Bolum baslik={t("compare.percentiles")} sutun={n} />
              {istatistikler.map((k) => {
                const dilimler = oyuncular.map((p) => s(p, k)?.pct90 ?? s(p, k)?.pct ?? null);
                // Dilim oyuncunun kendi pozisyonuna/ligine göre: farklı pozisyonlarda kıyas için ham değer
                const ham = oyuncular.map((p) => (yuzde(k) ? s(p, k)?.value : s(p, k)?.per90 ?? s(p, k)?.value) ?? null);
                const enIyi = enIyiler(ham, !TERS.has(k));
                return (
                  <Satir key={k} etiket={d.statName(k)} hucreler={oyuncular.map((p, i) => (
                    <DilimCubugu pct={dilimler[i]} value={s(p, k)?.value} per90={yuzde(k) ? null : s(p, k)?.per90}
                                 birim={yuzde(k) ? "%" : ""} enIyi={enIyi.has(i)} />
                  ))} />
                );
              })}
            </>
          )}
        </tbody>
      </table>
      <p className="mt-3 text-xs text-muted">
        {t("compare.note")}{farkliLig ? ` ${t("compare.leagueWarning")}` : ""}
      </p>
    </div>
  );
}

export default function ComparePage() {
  const { t } = useTranslation();
  const [params, setParams] = useSearchParams();
  const ids = kimlikler(params);
  const sorgular = useQueries({
    queries: ids.map((id) => ({
      queryKey: ["player", String(id)],
      queryFn: ({ signal }) => api.player(id, { signal }),
    })),
  });

  function guncelle(yeni) {
    const p = new URLSearchParams(params);
    yeni.length ? p.set("ids", yeni.join(",")) : p.delete("ids");
    setParams(p, { replace: true });
  }

  const hazir = sorgular.filter((q) => q.data).map((q) => q.data.player);
  const yukleniyor = sorgular.some((q) => q.isPending);
  const hata = sorgular.find((q) => q.isError && q.error.status !== 404);

  return (
    <div className="mx-auto max-w-6xl">
      <header className="mb-6 flex flex-wrap items-end justify-between gap-4">
        <div>
          <h1 className="font-display text-4xl font-bold tracking-wide sm:text-5xl">{t("compare.title")}</h1>
          <p className="mt-1 max-w-2xl text-muted">{t("compare.subtitle")}</p>
        </div>
        {ids.length < EN_FAZLA && (
          <div className="w-full sm:w-72">
            <PlayerPicker onSelect={(id) => guncelle([...ids, id])} exclude={ids}
                          placeholder={t("compare.addPlaceholder")} label={t("compare.add")} />
          </div>
        )}
      </header>

      {hata && <ErrorBox error={hata.error} onRetry={() => hata.refetch()} />}
      {ids.length === 0 && <Empty>{t("compare.empty")}</Empty>}
      {yukleniyor && hazir.length === 0 && ids.length > 0 && (
        <div className="h-64 animate-pulse rounded-sm bg-panel" aria-busy="true" aria-label={t("common.loading")} />
      )}
      {hazir.length > 0 && (
        <>
          {hazir.length === 1 && <p className="mb-4 text-sm text-muted">{t("compare.addMore")}</p>}
          <Tablo oyuncular={hazir} cikar={(id) => guncelle(ids.filter((x) => x !== id))} />
        </>
      )}
    </div>
  );
}
