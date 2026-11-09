import { useQuery } from "@tanstack/react-query";
import clsx from "clsx";
import { ArrowLeft, Columns3, HeartPulse, Search } from "lucide-react";
import { useState } from "react";
import { useTranslation } from "react-i18next";
import { Link, useNavigate, useParams } from "react-router";

import { api } from "../api/client";
import { BodyMap } from "../components/bodymap";
import { PercentileBar, RatingStrip, ValueChart } from "../components/charts";
import { PositionPitch, ShotMap } from "../components/pitch";
import { DataLevel, Empty, ErrorBox, Loading, Panel } from "../components/ui";
import { WatchButton } from "../components/watch";
import { useDomain, useFormat } from "../i18n";
import { BUTCELER, FIZIKSEL, POZISYON_ISTATISTIKLERI, yuzde } from "../lib/stats";
import { bolgeOzeti, bolgesi, pencereBaslangici, pencerede } from "../lib/vucut";
import KosuMaclari from "./KosuMaclari";
import OyunBolumu from "./OyunBolumu";

function Bilgi({ etiket, children }) {
  return (
    <div>
      <dt className="text-xs text-muted">{etiket}</dt>
      <dd className="num mt-0.5 text-lg">{children ?? "—"}</dd>
    </div>
  );
}

function Baslik({ p }) {
  const { t } = useTranslation();
  const f = useFormat();
  const d = useDomain();
  const rolAdi = p.role && d.roleName(p.role.position_group, p.role.role);
  const rol = rolAdi && (p.role.probability < 0.5
    ? `${rolAdi}. ${t("player.roleMixed", { pct: Math.round(p.role.probability * 100) })}`
    : rolAdi);

  return (
    <header className="grid gap-6 md:grid-cols-[minmax(0,1fr)_9.5rem]">
      <div className="min-w-0">
        <h1 className="font-display text-4xl font-bold leading-none tracking-wide sm:text-6xl">{p.name}</h1>
        <p className="mt-3 flex flex-wrap items-center gap-2 text-muted">
          <DataLevel level={p.data_level} />
          <span className="text-text">{p.club ?? t("player.clubless")}</span>
          {p.competition && <span>{p.competition}, {f.ulke(p.country)}</span>}
        </p>

        {rol && <p className="mt-1.5 text-sm text-muted">{rol}</p>}

        <div className="mt-4 flex flex-wrap gap-2">
          <WatchButton id={p.id} />
          <Link to={`/karsilastir?ids=${p.id}`}
                className="inline-flex items-center gap-1.5 rounded-sm border border-line px-3 py-1.5 text-sm text-muted hover:border-line-strong hover:text-text">
            <Columns3 className="size-4" aria-hidden /> {t("compare.action")}
          </Link>
        </div>

        {p.current_injury && (
          <p className="mt-4 flex items-center gap-2 rounded-sm bg-warn-soft px-3 py-2 text-sm text-warn">
            <HeartPulse className="size-4 shrink-0" aria-hidden />
            {t("player.injured", { injury: p.current_injury.injury_raw })}
            {p.current_injury.date_until
              ? t("player.returnDate", { date: f.tarih(p.current_injury.date_until) })
              : t("player.returnUnknown")}
          </p>
        )}

        {!p.is_active && (
          <p className="mt-4 rounded-sm bg-panel-2 px-3 py-2 text-sm text-muted">{t("player.inactive")}</p>
        )}

        <dl className="mt-6 grid grid-cols-3 gap-x-6 gap-y-4 sm:grid-cols-4 xl:grid-cols-7">
          <Bilgi etiket={t("player.age")}>{p.age}</Bilgi>
          <Bilgi etiket={t("player.position")}><span className="font-sans text-base">{d.positionName(p)}</span></Bilgi>
          <Bilgi etiket={t("player.foot")}><span className="font-sans text-base">{d.footName(p.foot)}</span></Bilgi>
          <Bilgi etiket={t("player.height")}>{p.height_cm ? t("player.heightValue", { cm: p.height_cm }) : "—"}</Bilgi>
          <Bilgi etiket={t("player.nationality")}><span className="font-sans text-base">{f.ulke(p.nationality)}</span></Bilgi>
          <Bilgi etiket={t("player.contract")}>{p.contract_until ? new Date(p.contract_until).getFullYear() : "—"}</Bilgi>
          <Bilgi etiket={t("player.marketValue")}><span className="text-accent">{f.euro(p.market_value_eur)}</span></Bilgi>
        </dl>
      </div>

      {p.positions.length > 0 ? (
        <figure className="mx-auto w-40 md:w-full">
          <PositionPitch positions={p.positions} className="w-full" />
          <figcaption className="mt-1 text-center text-xs text-muted">{t("player.positionsCaption")}</figcaption>
        </figure>
      ) : (
        <div className="hidden md:block" />
      )}
    </header>
  );
}

function BuSezon({ p }) {
  const { t } = useTranslation();
  const f = useFormat();
  const d = useDomain();
  const s = p.current_season;

  if (!s) return <Empty>{t("player.noSeason")}</Empty>;

  const stats = s.stats || {};
  const secilen = (POZISYON_ISTATISTIKLERI[p.position] ?? POZISYON_ISTATISTIKLERI.Attack)
    .filter((k) => stats[k]?.pct90 != null || stats[k]?.pct != null);
  const fiziksel = FIZIKSEL.filter((k) => stats[k]?.value != null);

  // FotMob mesafeyi metre verir → km; hız km/saat
  const fizikselDeger = {
    physical_metrics_distance_covered: (x) => `${f.ondalik((x.per90 ?? x.value) / 1000, 1)} km`,
    physical_metrics_number_of_sprints: (x) => f.ondalik(x.per90 ?? x.value, 1),
    physical_metrics_intensive_runs: (x) => f.ondalik(x.per90 ?? x.value, 1),
    physical_metrics_topspeed: (x) => `${f.ondalik(x.value, 1)} ${t("player.kmh")}`,
  };

  return (
    <div>
      <dl className="mb-5 grid grid-cols-4 gap-4">
        <Bilgi etiket={t("player.minutes")}>{f.sayi(s.minutes)}</Bilgi>
        <Bilgi etiket={t("player.goals")}>{stats.goals?.value ?? 0}</Bilgi>
        <Bilgi etiket={t("player.assists")}>{stats.assists?.value ?? 0}</Bilgi>
        <Bilgi etiket={t("player.rating")}>{stats.rating?.value ? f.ondalik(stats.rating.value, 2) : "—"}</Bilgi>
      </dl>

      {secilen.length > 0 ? (
        <>
          <p className="mb-1 text-xs text-muted">{t("player.percentileNote")}</p>
          <div className="grid gap-x-8 sm:grid-cols-2">
            {secilen.map((k) => (
              <PercentileBar key={k} label={d.statName(k)} value={stats[k].value}
                             per90={yuzde(k) ? null : stats[k].per90} pct={stats[k].pct90 ?? stats[k].pct}
                             birim={yuzde(k) ? "%" : ""} />
            ))}
          </div>
        </>
      ) : (
        <Empty>{t("player.limited", { level: d.dataLevel[p.data_level] ?? t("player.limitedNoLevel") })}</Empty>
      )}

      {fiziksel.length > 0 && (
        <div className="mt-5 border-t border-line pt-4">
          <dl className="grid grid-cols-2 gap-4 sm:grid-cols-4">
            {fiziksel.map((k) => (
              <Bilgi key={k} etiket={k === "physical_metrics_topspeed" ? d.statName(k)
                : `${d.statName(k)} ${t(stats[k].per90 != null ? "player.per90Suffix" : "player.seasonTotalSuffix")}`}>
                {fizikselDeger[k](stats[k])}
              </Bilgi>
            ))}
          </dl>
          {s.physical_source === "bundesliga" && <p className="mt-2 text-xs text-muted">{t("physical.bundesligaNote")}</p>}
        </div>
      )}
    </div>
  );
}

// Etki log10 ölçeğinde: 0,3 → değeri ×2 (+%100)
function etkiYuzdesi(effectLog10) {
  return Math.round((10 ** effectLog10 - 1) * 100);
}

const ONDALIKLI = new Set(["goals_p90", "assists_p90", "ga_p90", "ga_p90_prev", "cards_p90"]);

function useEtkenEtiketi() {
  const f = useFormat();
  const d = useDomain();

  return (x) => {
    const sablon = d.valueFactor[x.feature] ?? x.feature;
    const deger = ONDALIKLI.has(x.feature) ? f.ondalik(x.value, 2) : f.sayi(x.value);
    return sablon.replace("{{value}}", deger);
  };
}

function Etkenler({ factors }) {
  const { t } = useTranslation();
  const etiket = useEtkenEtiketi();

  return (
    <ul className="space-y-1 text-sm">
      {factors.map((x) => {
        const pct = etkiYuzdesi(x.effect_log10);
        return (
          <li key={x.feature} className="flex justify-between gap-3">
            <span className="min-w-0 truncate">{etiket(x)}</span>
            <span className={clsx("num shrink-0", pct >= 0 ? "text-accent" : "text-warn")}>
              {t("player.effect", { sign: pct >= 0 ? "+" : "−", pct: Math.abs(pct) })}
            </span>
          </li>
        );
      })}
    </ul>
  );
}

function DegerKarti({ p }) {
  const { t } = useTranslation();
  const f = useFormat();
  const v = p.valuation;
  const pt = p.potential;

  if (!v) return <Empty>{t("player.noValuation")}</Empty>;

  const guvenli = v.confidence !== "low" && v.ratio != null;
  const karar = v.ratio >= 1.5 ? "under" : v.ratio <= 0.67 ? "over" : "fair";

  return (
    <div>
      <dl className="grid grid-cols-2 gap-4">
        <Bilgi etiket={t("player.marketValueShort")}>{f.euro(v.market_value_eur)}</Bilgi>
        <Bilgi etiket={t("player.fairValue")}>
          <span className={clsx("text-2xl", guvenli ? "text-accent" : "text-muted")}>{f.euro(v.fair_value_eur)}</span>
        </Bilgi>
      </dl>

      <p className="mt-2 flex flex-wrap items-center gap-2 text-sm">
        {guvenli && (
          <span className={clsx("rounded-sm px-2 py-0.5", karar === "over" ? "bg-warn-soft text-warn" : "bg-accent-soft text-text")}>
            {t(`player.valueVerdict.${karar}`)}
          </span>
        )}
        <span className="text-muted">{t(`player.confidence.${v.confidence}`)}</span>
      </p>

      {v.factors?.length > 0 && (
        <div className="mt-4">
          <p className="mb-1 text-xs text-muted">{t("player.valueDrivers")}</p>
          <Etkenler factors={v.factors} />
        </div>
      )}

      {pt && (
        <div className="mt-5 border-t border-line pt-4">
          <h3 className="mb-2 font-display text-base font-semibold tracking-wide">{t("player.potentialTitle")}</h3>
          <dl className="grid grid-cols-2 gap-4">
            <Bilgi etiket={t("player.in2years")}>{f.euro(pt.value_2y_eur)}</Bilgi>
            <Bilgi etiket={t("player.growth2y")}>
              {t("player.effect", { sign: pt.growth_factor >= 1 ? "+" : "−", pct: Math.abs(Math.round((pt.growth_factor - 1) * 100)) })}
            </Bilgi>
          </dl>
          <p className="mt-2 text-sm">{t("player.potentialPct", { pct: Math.round(pt.percentile) })}</p>
          <p className="mt-2 text-xs text-muted">{t("player.potentialNote")}</p>
        </div>
      )}

      <p className="mt-4 text-xs text-muted">{t("player.valueNote")}</p>
    </div>
  );
}

// "Daha ucuz bul": oyuncunun değerinin altındaki en yüksek bütçe basamağı
function ucuzBagla(p) {
  const butce = [...BUTCELER].reverse().find((b) => b < (p.market_value_eur ?? 0));
  const q = new URLSearchParams({ similar_to: p.id, position: p.position ?? "" });
  if (butce) q.set("max_value", butce);
  if (!p.position) q.delete("position");
  return `/kesif?${q}`;
}

const BENZER_SAYISI = 8;

function Benzerler({ p }) {
  const { t } = useTranslation();
  const f = useFormat();
  const d = useDomain();
  // Benzerlik tarza bakar; "aynı seviye" lig gücü ve piyasa değeri yakın olanları bırakır
  const [seviye, setSeviye] = useState("same");
  const benzer = useQuery({
    queryKey: ["player", String(p.id), "similar", seviye],
    queryFn: ({ signal }) => api.playerSimilar(p.id, seviye, { signal }),
  });

  if (benzer.isPending) return <Loading rows={3} />;
  if (benzer.isError) return <ErrorBox error={benzer.error} onRetry={() => benzer.refetch()} />;
  if (!benzer.data.candidates) return <Empty>{t("player.noSimilar")}</Empty>;

  const { players } = benzer.data;
  const az = seviye === "same" && players.length < BENZER_SAYISI && benzer.data.candidates > players.length;

  return (
    <div>
      <div role="radiogroup" aria-label={t("player.similarLevel.label")} className="mb-3 flex flex-wrap gap-2">
        {["same", "all"].map((s) => (
          <button key={s} type="button" role="radio" aria-checked={seviye === s} onClick={() => setSeviye(s)}
                  className={clsx("rounded-sm border px-3 py-1 text-xs",
                                  seviye === s ? "border-accent text-accent" : "border-line hover:border-line-strong")}>
            {t(`player.similarLevel.${s}`)}
          </button>
        ))}
      </div>
      {az && (
        <p className="mb-2 text-xs text-muted">
          {players.length ? t("player.similarLevel.few", { count: players.length }) : t("player.similarLevel.none")}{" "}
          <button type="button" onClick={() => setSeviye("all")} className="text-accent hover:underline">
            {t("player.similarLevel.showAll")}
          </button>
        </p>
      )}
      <ol>
        {players.map((o) => (
          <li key={o.id} className="grid grid-cols-[minmax(0,1fr)_auto] gap-3 border-b border-line py-2 text-sm">
            <div className="min-w-0">
              <Link to={`/oyuncular/${o.id}`} className="font-medium hover:text-accent">{o.name}</Link>
              <p className="truncate text-xs text-muted">{o.age}, {d.positionName(o)}, {o.club ?? "—"}</p>
            </div>
            <div className="text-right">
              <div className="num">{f.euro(o.market_value_eur)}</div>
              <div className="text-xs text-muted">{t("player.similarScore", { pct: Math.round(o.score * 100) })}</div>
            </div>
          </li>
        ))}
      </ol>
      {benzer.data.model && <p className="mt-2 text-xs text-muted">{t(`player.similarModel.${benzer.data.model}`)}</p>}
      <Link to={ucuzBagla(p)}
            className="mt-3 inline-flex items-center gap-1.5 rounded-sm border border-line px-3 py-1.5 text-sm hover:border-accent hover:text-accent">
        <Search className="size-4" aria-hidden /> {t("player.findCheaper")}
      </Link>
    </div>
  );
}

function RiskKarti({ risk }) {
  const { t } = useTranslation();
  const f = useFormat();

  if (!risk) return <Empty>{t("player.risk.none")}</Empty>;

  const yuzde = (p) => f.olasilik(p);
  const pct = risk.percentile ?? 50;
  const dilim = pct >= 50
    ? t("player.risk.top", { value: Math.max(1, Math.round(100 - pct)) })
    : t("player.risk.bottom", { value: Math.max(1, Math.round(pct)) });
  const artiran = (risk.factors ?? []).filter((x) => x.effect > 0);
  const azaltan = (risk.factors ?? []).filter((x) => x.effect < 0);
  // Kas sakatlığı hiç yoksa model 3650 gün (10 yıl) kullanır; koça "3.650 gün" yerine anlamını yaz
  const etiket = (x) => (x.feature === "days_since_muscle" && x.value >= 3650
    ? t("player.risk.factor.noMuscle")
    : t(`player.risk.factor.${x.feature}`, { value: f.sayi(x.value), defaultValue: x.feature }));

  return (
    <div>
      <dl className="grid grid-cols-2 gap-4">
        <Bilgi etiket={t("player.risk.in180")}><span className="text-2xl">{yuzde(risk.p_injury_180)}</span></Bilgi>
        <Bilgi etiket={t("player.risk.in365")}><span className="text-2xl">{yuzde(risk.p_injury_365)}</span></Bilgi>
      </dl>

      <div className="mt-3">
        <div className="relative h-1.5 rounded-full bg-gradient-to-r from-accent via-level-b to-warn" aria-hidden>
          <span className="absolute top-1/2 size-3 -translate-x-1/2 -translate-y-1/2 rounded-full border-2 border-bg bg-text"
                style={{ left: `${pct}%` }} />
        </div>
        <p className="mt-2 text-sm">{dilim}</p>
      </div>

      {(artiran.length > 0 || azaltan.length > 0) && (
        <div className="mt-4 grid grid-cols-2 gap-4 text-sm">
          <div>
            <p className="mb-1 text-xs text-muted">{t("player.risk.up")}</p>
            <ul className="space-y-1">{artiran.map((x) => <li key={x.feature} className="text-warn">+ {etiket(x)}</li>)}</ul>
          </div>
          <div>
            <p className="mb-1 text-xs text-muted">{t("player.risk.down")}</p>
            <ul className="space-y-1">{azaltan.map((x) => <li key={x.feature} className="text-accent">− {etiket(x)}</li>)}</ul>
          </div>
        </div>
      )}

      <p className="mt-4 text-xs text-muted">{t("player.risk.definition")} {t("player.risk.note")}</p>
    </div>
  );
}

const SIDDET_RENGI = { minimal: "bg-line-strong", mild: "bg-level-b", moderate: "bg-warn", severe: "bg-danger" };

function Sakatliklar({ injuries, level }) {
  const { t } = useTranslation();
  const f = useFormat();
  const d = useDomain();
  const [pencere, setPencere] = useState("3y");
  const [bolge, setBolge] = useState(null);

  if (!injuries.length) {
    return (
      <Empty>
        {t("player.noInjuries")}
        {level === "C" || level === "B" ? t("player.injuriesMayBeMissing") : ""}
      </Empty>
    );
  }

  const ucYil = new Date();
  ucYil.setFullYear(ucYil.getFullYear() - 3);
  const son = injuries.filter((i) => i.date_from && new Date(i.date_from) >= ucYil);
  const baslangic = pencereBaslangici(pencere);
  const ozet = bolgeOzeti(injuries, baslangic);
  // Bölge seçiliyse liste haritayla aynı sayıları göstersin: o bölge + seçili dönem
  const liste = bolge ? injuries.filter((i) => bolgesi(i) === bolge && pencerede(i, baslangic)) : injuries;

  return (
    <div>
      <BodyMap ozet={ozet} pencere={pencere} secili={bolge} onSec={setBolge}
               onPencere={(p) => { setPencere(p); setBolge(null); }} />
      {bolge && (
        <p className="mb-2 flex flex-wrap items-center justify-between gap-2 text-sm">
          <span>{t("player.bodyMap.filtered", { region: d.bodyPart[bolge] ?? bolge })}</span>
          <button type="button" onClick={() => setBolge(null)} className="text-xs text-accent hover:underline">
            {t("player.bodyMap.clear")}
          </button>
        </p>
      )}
      <dl className="mb-3 grid grid-cols-3 gap-4">
        <Bilgi etiket={t("player.injuries3y")}>{son.length}</Bilgi>
        <Bilgi etiket={t("player.daysOut3y")}>{f.sayi(son.reduce((top, i) => top + (i.days_out || 0), 0))}</Bilgi>
        <Bilgi etiket={t("player.gamesMissed3y")}>{son.reduce((top, i) => top + (i.games_missed || 0), 0)}</Bilgi>
      </dl>
      <ol>
        {liste.slice(0, 12).map((i, n) => (
          <li key={n} className="grid grid-cols-[5.5rem_minmax(0,1fr)_auto] gap-3 border-b border-line py-2 text-sm">
            <span className="text-muted">{f.tarih(i.date_from)}</span>
            <span className="flex min-w-0 items-center gap-2" title={i.injury_raw}>
              <i className={`inline-block size-2 shrink-0 rounded-full ${SIDDET_RENGI[i.severity] ?? "bg-line"}`}
                 aria-label={i.severity ? d.severity[i.severity] : undefined} role={i.severity ? "img" : undefined} />
              <span className="truncate">{d.injuryName(i)}</span>
            </span>
            <span className="num text-right">
              {i.days_out != null ? t("player.days", { count: i.days_out }) : "?"}
              {i.games_missed ? <span className="text-muted">, {t("player.games", { count: i.games_missed })}</span> : null}
            </span>
          </li>
        ))}
      </ol>
      {liste.length > 12 && (
        <p className="mt-2 text-xs text-muted">{t("player.olderRecords", { count: liste.length - 12 })}</p>
      )}
      <ul className="mt-3 flex flex-wrap gap-x-4 gap-y-1 text-xs text-muted" aria-hidden>
        {Object.entries(SIDDET_RENGI).map(([k, renk]) => (
          <li key={k} className="flex items-center gap-1.5"><i className={`inline-block size-2 rounded-full ${renk}`} />{d.severity[k]}</li>
        ))}
      </ul>
    </div>
  );
}

function Sezonlar({ seasons }) {
  const { t } = useTranslation();
  const f = useFormat();
  const d = useDomain();

  if (!seasons.length) return <Empty>{t("player.noSeasons")}</Empty>;

  return (
    <div className="overflow-x-auto">
      <table className="w-full text-left text-sm">
        <thead>
          <tr className="border-b border-line-strong text-xs text-muted">
            <th scope="col" className="py-2 pr-3 font-medium">{t("player.colSeason")}</th>
            <th scope="col" className="py-2 pr-3 font-medium">{t("player.colCompetition")}</th>
            <th scope="col" className="py-2 pr-3 text-right font-medium">{t("player.colMinutes")}</th>
            <th scope="col" className="py-2 pr-3 text-right font-medium">{t("player.colGoals")}</th>
            <th scope="col" className="py-2 pr-3 text-right font-medium">{t("player.colAssists")}</th>
            <th scope="col" className="py-2 text-right font-medium">{t("player.colGa90")}</th>
          </tr>
        </thead>
        <tbody>
          {seasons.slice(0, 20).map((s, n) => {
            const g = s.stats?.goals?.value ?? 0;
            const a = s.stats?.assists?.value ?? 0;
            const ga90 = s.minutes ? ((g + a) * 90) / s.minutes : null;

            return (
              <tr key={n} className="border-b border-line">
                <td className="num py-2 pr-3">{s.season}</td>
                <td className="py-2 pr-3">
                  {d.competitionName(s.league_ref, s.league)}
                  {s.source === "fotmob" && <span className="ml-2 text-xs text-accent">{t("player.current")}</span>}
                </td>
                <td className="num py-2 pr-3 text-right">{f.sayi(s.minutes)}</td>
                <td className="num py-2 pr-3 text-right">{g}</td>
                <td className="num py-2 pr-3 text-right">{a}</td>
                <td className="num py-2 text-right">{ga90 != null ? f.ondalik(ga90, 2) : "—"}</td>
              </tr>
            );
          })}
        </tbody>
      </table>
    </div>
  );
}

function Transferler({ transfers }) {
  const { t } = useTranslation();
  const f = useFormat();

  if (!transfers.length) return <Empty>{t("player.noTransfers")}</Empty>;

  return (
    <ol>
      {transfers.slice(0, 8).map((tr, n) => (
        <li key={n} className="grid grid-cols-[5.5rem_minmax(0,1fr)_auto] gap-3 border-b border-line py-2 text-sm">
          <span className="text-muted">{f.tarih(tr.date)}</span>
          <span className="truncate">{tr.from_club_name} → {tr.to_club_name}</span>
          <span className="num text-right">
            {tr.fee_eur ? f.euro(tr.fee_eur) : <span className="text-muted">{tr.fee_eur === 0 ? t("player.free") : "—"}</span>}
          </span>
        </li>
      ))}
    </ol>
  );
}

export default function PlayerPage() {
  const { t } = useTranslation();
  const f = useFormat();
  const { id } = useParams();
  const navigate = useNavigate();

  const oyuncu = useQuery({ queryKey: ["player", id], queryFn: ({ signal }) => api.player(id, { signal }) });
  const gecmis = useQuery({ queryKey: ["player", id, "history"], queryFn: ({ signal }) => api.playerHistory(id, { signal }) });
  const maclar = useQuery({ queryKey: ["player", id, "matches"], queryFn: ({ signal }) => api.playerMatches(id, { signal }) });
  const sutlar = useQuery({ queryKey: ["player", id, "shots"], queryFn: ({ signal }) => api.playerShots(id, { signal }) });

  const geri = (
    <button type="button" onClick={() => (window.history.length > 1 ? navigate(-1) : navigate("/oyuncular"))}
            className="mb-5 inline-flex items-center gap-1.5 text-sm text-muted hover:text-text">
      <ArrowLeft className="size-4" aria-hidden /> {t("player.back")}
    </button>
  );

  if (oyuncu.isPending) return <div className="mx-auto max-w-6xl">{geri}<Loading rows={6} /></div>;

  if (oyuncu.isError) {
    return (
      <div className="mx-auto max-w-6xl">
        {geri}
        {oyuncu.error.status === 404 ? (
          <Empty>
            {t("player.notFound")}{" "}
            <Link to="/oyuncular" className="text-accent underline">{t("player.searchAgain")}</Link>
          </Empty>
        ) : (
          <ErrorBox error={oyuncu.error} onRetry={() => oyuncu.refetch()} />
        )}
      </div>
    );
  }

  const p = oyuncu.data.player;
  const sutListesi = sutlar.data?.shots ?? [];
  const xg = sutListesi.reduce((top, s) => top + (s.xg || 0), 0);

  return (
    <div className="mx-auto max-w-6xl">
      {geri}
      <Baslik p={p} />

      <div className="mt-10 grid gap-10 lg:grid-cols-[minmax(0,1.6fr)_minmax(0,1fr)]">
        <div className="space-y-10">
          <Panel title={p.current_season ? t("player.thisSeasonYear", { season: p.current_season.season }) : t("player.thisSeason")}>
            <BuSezon p={p} />
          </Panel>

          <OyunBolumu playerId={id} />

          <KosuMaclari playerId={id} />

          <Panel title={t("player.recentMatches")}>
            {maclar.isPending && <Loading rows={2} />}
            {maclar.isError && <ErrorBox error={maclar.error} onRetry={() => maclar.refetch()} />}
            {maclar.data && (maclar.data.matches.length
              ? <RatingStrip matches={maclar.data.matches} />
              : <Empty>{t("player.noMatches")}</Empty>)}
          </Panel>

          <Panel title={t("player.marketValueTitle")}>
            {gecmis.isPending && <Loading rows={3} />}
            {gecmis.isError && <ErrorBox error={gecmis.error} onRetry={() => gecmis.refetch()} />}
            {gecmis.data && (gecmis.data.market_values.length > 1
              ? <ValueChart values={gecmis.data.market_values} />
              : <Empty>{t("player.noValueHistory")}</Empty>)}
          </Panel>

          <Panel title={t("player.seasons")}>
            {gecmis.data && <Sezonlar seasons={gecmis.data.seasons} />}
          </Panel>
        </div>

        <div className="space-y-10">
          <Panel title={t("player.valueTitle")}>
            <DegerKarti p={p} />
          </Panel>

          <Panel title={t("player.similarTitle")}>
            <Benzerler p={p} />
          </Panel>

          <Panel title={t("player.shotMap")}
                 action={sutListesi.length > 0 && (
                   <span className="num text-sm text-muted">
                     {t("player.shotsSummary", {
                       shots: sutListesi.length,
                       goals: sutListesi.filter((s) => s.result === "Goal").length,
                       xg: f.ondalik(xg, 2),
                     })}
                   </span>
                 )}>
            {sutlar.isPending && <Loading rows={3} />}
            {sutlar.data && (sutListesi.length
              ? (
                <figure>
                  <ShotMap shots={sutListesi} className="w-full" />
                  <figcaption className="mt-2 text-xs text-muted">{t("player.shotCaption")}</figcaption>
                </figure>
              )
              : <Empty>{p.data_level === "A" ? t("player.noShots") : t("player.noShotData")}</Empty>)}
          </Panel>

          <Panel title={t("player.risk.title")}>
            <RiskKarti risk={p.injury_risk} />
          </Panel>

          <Panel title={t("player.injuries")}>
            {gecmis.isPending && <Loading rows={3} />}
            {gecmis.data && <Sakatliklar injuries={gecmis.data.injuries} level={p.data_level} />}
          </Panel>

          <Panel title={t("player.transfers")}>
            {gecmis.data && <Transferler transfers={gecmis.data.transfers} />}
          </Panel>
        </div>
      </div>
    </div>
  );
}
