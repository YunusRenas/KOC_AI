import { useQueries } from "@tanstack/react-query";
import { Fragment } from "react";
import { useTranslation } from "react-i18next";

import { api } from "../api/client";
import { Bolum, DilimCubugu, Satir } from "../components/dilim";
import { HeatMap } from "../components/pitch";
import { useFormat } from "../i18n";
import { FIZIKSEL_ANAHTARLAR, TERS, bolgeMetni, enIyiler, fizikselMetin, gosterilenDeger, macSatirlari } from "../lib/macVerisi";

const FORM_MAC = 5;

function Yukleniyor() {
  const { t } = useTranslation();
  return <div className="h-5 animate-pulse rounded-sm bg-panel" aria-busy="true" aria-label={t("common.loading")} />;
}

function Hata({ sorgu }) {
  const { t } = useTranslation();
  return (
    <div role="alert" className="font-sans text-xs text-muted">
      <p>{t("common.loadError")}</p>
      <button type="button" onClick={() => sorgu.refetch()} className="mt-1 text-accent hover:underline">{t("common.retry")}</button>
    </div>
  );
}

function Donem({ veri }) {
  const { t } = useTranslation();
  const f = useFormat();

  if (!veri.coverage?.stats) return <span className="font-sans text-xs text-muted">{t("compare.match.empty")}</span>;

  return (
    <div className="font-sans text-xs">
      <p>{t("compare.match.periodValue", { matches: veri.matches, minutes: f.sayi(veri.minutes), league: veri.competition_name })}</p>
      {veri.leagues?.length > 1 && (
        <p className="mt-1 text-muted">
          {veri.leagues.map((l) => t("compare.match.leagueSplit", { league: l.competition_name, minutes: f.sayi(l.minutes) })).join(" · ")}
        </p>
      )}
      {veri.minutes < veri.min_minutes && (
        <p className="mt-1 text-muted">{t("compare.match.minMinutes", { min: veri.min_minutes, minutes: f.sayi(veri.minutes) })}</p>
      )}
    </div>
  );
}

function Form({ veri }) {
  const { t } = useTranslation();
  const f = useFormat();
  const maclar = (veri.recent ?? []).filter((m) => m.rating != null).slice(0, FORM_MAC);

  if (!maclar.length) return "—";

  return (
    <div className="flex flex-wrap gap-x-2 text-xs">
      {maclar.map((m, i) => (
        <span key={i} title={t("compare.match.formTitle", { date: f.tarih(m.date), league: m.competition_name ?? m.competition })}>{f.ondalik(m.rating, 1)}</span>
      ))}
    </div>
  );
}

function Isi({ veri, ad }) {
  const { t } = useTranslation();

  if (!veri.heat) return <span className="font-sans text-xs text-muted">{t("compare.match.noHeatmap")}</span>;

  const metin = bolgeMetni(veri.zones, t);

  return (
    <div>
      <HeatMap grid={veri.heat.grid} cols={veri.heat.cols} rows={veri.heat.rows} count={veri.heat.matches}
               ariaLabel={t("compare.match.heatAria", { name: ad, count: veri.heat.matches })} className="mx-auto w-full max-w-[9rem]" />
      {metin && <p className="mt-1 text-center font-sans text-xs text-muted">{metin}</p>}
      <p className="text-center font-sans text-xs text-muted">{t("compare.match.heatMatches", { count: veri.heat.matches })}</p>
    </div>
  );
}

function GrupBasligi({ baslik, sutun }) {
  return (
    <tr>
      <th scope="colgroup" colSpan={sutun + 1} className="pb-1 pt-4 text-left font-display text-sm font-semibold tracking-wide text-muted">
        {baslik}
      </th>
    </tr>
  );
}

const kapsamli = (veri) => (veri?.coverage?.stats ? veri : null);

function StatHucre({ veri, k, enIyi }) {
  const { t } = useTranslation();
  const f = useFormat();
  const s = veri.stats?.[k];
  const deger = gosterilenDeger(k, s);

  if (deger == null) {
    return FIZIKSEL_ANAHTARLAR.has(k) ? <span className="text-xs text-muted">{t("physical.noDataShort")}</span> : "—";
  }

  return (
    <div>
      <DilimCubugu pct={s.percentile} per90={deger} value={deger} birim="" enIyi={enIyi}
                   hazirMetin={fizikselMetin(k, s, f, t) ?? undefined} />
      {s.pct != null && <span className="text-xs text-muted">{t("player.matchProfile.accuracy", { pct: Math.round(s.pct) })}</span>}
      {s.source === "bundesliga" && <span className="text-xs text-muted">{t("physical.seasonTotal")}</span>}
    </div>
  );
}

export default function MacVerisiBolumu({ oyuncular }) {
  const { t } = useTranslation();
  const n = oyuncular.length;
  const sorgular = useQueries({
    queries: oyuncular.map((p) => ({
      queryKey: ["profile-12m", String(p.id)],
      queryFn: ({ signal }) => api.playerProfile12m(p.id, { signal }),
    })),
  });
  const veriler = sorgular.map((q) => q.data ?? null);
  const satirlar = macSatirlari(veriler);
  const farkliLig = new Set(veriler.filter(kapsamli).map((v) => v.competition)).size > 1;

  // Her hücre kendi durumunu gösterir: yükleniyor, hata (hata ve yeniden deneme Dönem hücresinde) ya da veri
  const hucreler = (goster, donem = false) => sorgular.map((q, i) => {
    if (q.isPending) return <Yukleniyor />;
    if (q.isError) return donem ? <Hata sorgu={q} /> : null;
    const v = donem ? veriler[i] : kapsamli(veriler[i]);
    return v ? goster(v, i) : null;
  });

  return (
    <>
      <Bolum baslik={t("compare.match.title")} sutun={n} />
      <Satir etiket={t("compare.match.period")}
             hucreler={hucreler((v) => <Donem veri={v} />, true)} />
      <Satir etiket={t("compare.match.form")} hucreler={hucreler((v) => <Form veri={v} />)} />

      {satirlar.map(({ grup, anahtarlar }) => (
        <Fragment key={grup}>
          <GrupBasligi baslik={t(`compare.match.group.${grup}`)} sutun={n} />
          {anahtarlar.map((k) => {
            const enIyi = enIyiler(veriler.map((v) => gosterilenDeger(k, v?.stats?.[k]) ?? null), !TERS.has(k));

            return (
              <Satir key={k} etiket={t(`player.matchProfile.stat.${k}`)}
                     hucreler={hucreler((v, i) => <StatHucre veri={v} k={k} enIyi={enIyi.has(i)} />)} />
            );
          })}
        </Fragment>
      ))}

      <Satir etiket={t("compare.match.heat")} hucreler={hucreler((v, i) => <Isi veri={v} ad={oyuncular[i].name ?? v.player?.name} />)} />
      {farkliLig && (
        <tr>
          <td colSpan={n + 1} className="pt-2 text-xs text-muted">{t("compare.match.leagueNote")}</td>
        </tr>
      )}
    </>
  );
}
