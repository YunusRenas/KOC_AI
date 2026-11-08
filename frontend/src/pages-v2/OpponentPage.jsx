import { useQuery } from "@tanstack/react-query";
import clsx from "clsx";
import { HeartPulse, X } from "lucide-react";
import { useTranslation } from "react-i18next";
import { Link, useSearchParams } from "react-router";

import { api } from "../api/client";
import { GoalTiming } from "../components/charts";
import { ClubPicker } from "../components/picker";
import { LineupPitch, ShotMap } from "../components/pitch";
import { DataLevel, Empty, ErrorBox, Loading, Panel } from "../components/ui";
import { useDomain, useFormat } from "../i18n";
import { useMyTeam } from "../lib/useMyTeam";
import RakipFiziksel from "./RakipFiziksel";
import { Bolgeler, KilitPasorler, OrtalamaDizilis, ZayifHalkalar } from "./RakipOyunBolumu";
import { BizimDizilis, TaktikBolumu } from "./TaktikBolumu";

const MAC_SAYILARI = [5, 10, 20, 38];
const SONUC_RENGI = { W: "bg-accent text-accent-ink", D: "bg-line-strong text-text", L: "bg-warn text-bg" };

function Bilgi({ etiket, children }) {
  return (
    <div>
      <dt className="text-xs text-muted">{etiket}</dt>
      <dd className="num mt-0.5 text-lg">{children ?? "—"}</dd>
    </div>
  );
}

// Hücum/savunma gücü: log ölçeğinden "lig ortalamasına göre %" (savunmada + = daha az gol yer)
function GucYuzdesi({ deger }) {
  const f = useFormat();
  if (deger == null) return "—";
  const pct = Math.round((Math.exp(deger) - 1) * 100);
  return <span className={pct >= 0 ? "text-accent" : "text-warn"}>{pct >= 0 ? "+" : "−"}{f.yuzde(Math.abs(pct))}</span>;
}

function Baslik({ kulup, ozet }) {
  const { t } = useTranslation();
  const f = useFormat();
  const g = kulup.strength;
  const ayniLigde = g?.league && g.league === kulup.competition_key;

  return (
    <header>
      <h2 className="font-display text-4xl font-bold leading-none tracking-wide sm:text-5xl">{kulup.name}</h2>
      <p className="mt-2 flex flex-wrap items-center gap-2 text-muted">
        <DataLevel level={kulup.data_level} />
        {kulup.competition && <span>{kulup.competition}, {f.ulke(kulup.country)}</span>}
      </p>
      <dl className="mt-5 grid grid-cols-3 gap-x-6 gap-y-4 sm:grid-cols-6">
        <Bilgi etiket={t("opponent.elo")}>{kulup.elo != null ? f.sayi(kulup.elo) : "—"}</Bilgi>
        <Bilgi etiket={t("opponent.squadValue")}>{f.euro(kulup.squad_value_eur)}</Bilgi>
        <Bilgi etiket={t("opponent.attack")}>{ayniLigde ? <GucYuzdesi deger={g.attack} /> : "—"}</Bilgi>
        <Bilgi etiket={t("opponent.defence")}>{ayniLigde ? <GucYuzdesi deger={g.defence} /> : "—"}</Bilgi>
        {ozet && <Bilgi etiket={t("opponent.record", { count: ozet.matches })}>{`${ozet.w}-${ozet.d}-${ozet.l}`}</Bilgi>}
        {ozet && <Bilgi etiket={t("opponent.goals")}>{`${ozet.goals_for}:${ozet.goals_against}`}</Bilgi>}
      </dl>
      {ayniLigde && <p className="mt-2 text-xs text-muted">{t("opponent.strengthNote")}</p>}
    </header>
  );
}

function Form({ ozet }) {
  const { t } = useTranslation();
  const f = useFormat();
  const d = useDomain();

  return (
    <div>
      <ol className="flex flex-wrap gap-1.5">
        {[...ozet.form].reverse().map((m) => (
          <li key={`${m.date}-${m.opponent}`} className="group relative">
            <span className={clsx("grid size-8 place-items-center rounded-sm font-display text-sm font-bold", SONUC_RENGI[m.result])}
                  aria-label={t(`opponent.result.${m.result}`)}>
              {t(`opponent.resultShort.${m.result}`)}
            </span>
            <span className="pointer-events-none absolute bottom-full left-1/2 z-10 mb-1 hidden -translate-x-1/2 whitespace-nowrap rounded-sm border border-line bg-panel px-2 py-1 text-xs group-hover:block">
              {f.gunAy(m.date)} · {m.is_home ? t("opponent.vsHome", { team: m.opponent }) : t("opponent.vsAway", { team: m.opponent })}{" "}
              <span className="num">{m.gf}–{m.ga}</span>
              {m.formation ? ` · ${m.formation}` : ""} · {d.competitionName(m.competition)}
            </span>
          </li>
        ))}
      </ol>
      <p className="mt-1 text-xs text-muted">{t("opponent.formNote")}</p>

      <dl className="mt-4 grid grid-cols-2 gap-4 sm:grid-cols-4">
        <Bilgi etiket={t("opponent.ppgHome")}>{f.ondalik(ozet.home.ppg, 2)}</Bilgi>
        <Bilgi etiket={t("opponent.ppgAway")}>{f.ondalik(ozet.away.ppg, 2)}</Bilgi>
        <Bilgi etiket={t("opponent.xgAvg")}>
          {ozet.xg_for_avg != null ? `${f.ondalik(ozet.xg_for_avg, 2)} : ${f.ondalik(ozet.xg_against_avg, 2)}` : "—"}
        </Bilgi>
        <Bilgi etiket={t("opponent.possession")}>{ozet.possession_avg != null ? f.yuzde(ozet.possession_avg) : "—"}</Bilgi>
      </dl>
    </div>
  );
}

function Tahmin({ benim, rakip, saha }) {
  const { t } = useTranslation();
  const f = useFormat();
  const [ev, dep] = saha === "ev" ? [benim.id, rakip.id] : [rakip.id, benim.id];
  const q = useQuery({
    queryKey: ["predict", ev, dep],
    queryFn: ({ signal }) => api.predict(ev, dep, { signal }),
  });

  if (q.isPending) return <Loading rows={2} />;
  if (q.isError) return <ErrorBox error={q.error} onRetry={() => q.refetch()} />;
  if (!q.data.prediction) return <Empty>{t("opponent.noPrediction")}</Empty>;

  const p = q.data.prediction;
  // Benim takımım açısından: kazanırım / berabere / kaybederim
  const [kazan, kaybet] = saha === "ev" ? [p.home_win, p.away_win] : [p.away_win, p.home_win];
  const [benimXg, rakipXg] = saha === "ev" ? [p.home_xg, p.away_xg] : [p.away_xg, p.home_xg];
  const parcalar = [
    { k: "win", p: kazan, renk: "bg-chart-for" },
    { k: "draw", p: p.draw, renk: "bg-line-strong" },
    { k: "loss", p: kaybet, renk: "bg-chart-against" },
  ];

  return (
    <div>
      <div className="flex h-3 gap-[2px] overflow-hidden rounded-[4px]" aria-hidden>
        {parcalar.map((x) => <div key={x.k} className={x.renk} style={{ width: `${x.p * 100}%` }} />)}
      </div>
      <dl className="mt-3 grid grid-cols-3 gap-4">
        {parcalar.map((x) => (
          <div key={x.k}>
            <dt className="flex items-center gap-1.5 text-xs text-muted"><i className={clsx("inline-block size-2.5 rounded-[2px]", x.renk)} />{t(`opponent.p.${x.k}`, { team: benim.name })}</dt>
            <dd className="num mt-0.5 text-2xl">{f.yuzde(x.p * 100)}</dd>
          </div>
        ))}
      </dl>
      <dl className="mt-4 grid grid-cols-2 gap-4 sm:grid-cols-4">
        <Bilgi etiket={t("opponent.expectedGoals")}>{`${f.ondalik(benimXg, 1)} : ${f.ondalik(rakipXg, 1)}`}</Bilgi>
        <Bilgi etiket={t("opponent.over25")}>{f.yuzde(p.over_2_5 * 100)}</Bilgi>
        <Bilgi etiket={t("opponent.btts")}>{f.yuzde(p.btts * 100)}</Bilgi>
        <Bilgi etiket={t("opponent.likelyScores")}>
          <span className="text-base">
            {p.scores.slice(0, 3).map((s) => {
              const [a, b] = saha === "ev" ? [s.home, s.away] : [s.away, s.home];
              return `${a}–${b}`;
            }).join(", ")}
          </span>
        </Bilgi>
      </dl>
      <p className="mt-3 text-xs text-muted">{t(`opponent.method.${p.method}`)} {t("opponent.predictionNote")}</p>
    </div>
  );
}

function Dizilisler({ satirlar }) {
  const { t } = useTranslation();

  if (!satirlar.length) return <Empty>{t("opponent.noFormations")}</Empty>;

  return (
    <ul>
      {satirlar.map((d) => (
        <li key={d.formation} className="grid grid-cols-[5rem_minmax(0,1fr)_auto] items-center gap-3 border-b border-line py-2 text-sm">
          <span className="num text-base">{d.formation}</span>
          <div className="h-1.5 rounded-full bg-panel-2" aria-hidden>
            <div className="h-full rounded-full bg-accent" style={{ width: `${d.share * 100}%` }} />
          </div>
          <span className="num text-right text-muted">
            {t("opponent.formationRow", { count: d.matches, w: d.w, d: d.d, l: d.l, gf: d.goals_for, ga: d.goals_against })}
          </span>
        </li>
      ))}
    </ul>
  );
}

function MuhtemelOnbir({ xi, kapsam }) {
  const { t } = useTranslation();

  if (!xi) return <Empty>{kapsam.lineups ? t("opponent.noPositions") : t("opponent.noLineups")}</Empty>;

  return (
    <div className="grid gap-4 sm:grid-cols-[minmax(0,15rem)_minmax(0,1fr)]">
      <figure>
        <LineupPitch players={xi.players} className="w-full" />
        <figcaption className="mt-1 text-xs text-muted">{t("opponent.xiCaption", { count: xi.based_on_matches })}</figcaption>
      </figure>
      <ol className="text-sm">
        {[...xi.players].reverse().map((p) => (
          <li key={p.player_ref} className="flex items-baseline justify-between gap-3 border-b border-line py-1.5">
            <span className="min-w-0">
              {p.player_id ? <Link to={`/oyuncular/${p.player_id}`} className="hover:text-accent">{p.name}</Link> : p.name}
              {p.alternatives.length > 0 && (
                <span className="block truncate text-xs text-muted">
                  {t("opponent.alternative", { names: p.alternatives.map((a) => a.name).join(", ") })}
                </span>
              )}
            </span>
            <span className={clsx("num shrink-0 text-xs", p.confidence >= 0.5 ? "text-muted" : "text-warn")}>
              {t("opponent.xiConfidence", { pct: Math.round(p.confidence * 100) })}
            </span>
          </li>
        ))}
      </ol>
    </div>
  );
}

function KilitOyuncular({ oyuncular, kapsam }) {
  const { t } = useTranslation();
  const f = useFormat();
  const d = useDomain();

  if (!oyuncular.length) return <Empty>{t("opponent.noLineups")}</Empty>;

  return (
    <div className="overflow-x-auto">
      <table className="w-full min-w-[30rem] text-left text-sm">
        <thead>
          <tr className="border-b border-line-strong text-xs text-muted">
            <th scope="col" className="py-2 pr-3 font-medium">{t("opponent.colPlayer")}</th>
            <th scope="col" className="py-2 pr-3 text-right font-medium">{t("opponent.colMinutes")}</th>
            <th scope="col" className="py-2 pr-3 text-right font-medium">{t("opponent.colGoals")}</th>
            <th scope="col" className="py-2 pr-3 text-right font-medium">{t("opponent.colAssists")}</th>
            {kapsam.shots && <th scope="col" className="py-2 pr-3 text-right font-medium">xG</th>}
            <th scope="col" className="py-2 text-right font-medium">{t("opponent.colRating")}</th>
          </tr>
        </thead>
        <tbody>
          {oyuncular.map((o) => (
            <tr key={o.player_ref} className="border-b border-line">
              <td className="py-2 pr-3">
                {o.player_id ? <Link to={`/oyuncular/${o.player_id}`} className="hover:text-accent">{o.name}</Link> : o.name}
                <span className="block text-xs text-muted">{d.positionName(o)}</span>
              </td>
              <td className="num py-2 pr-3 text-right">{f.sayi(o.minutes)}</td>
              <td className="num py-2 pr-3 text-right">{o.goals}</td>
              <td className="num py-2 pr-3 text-right">{o.assists}</td>
              {kapsam.shots && <td className="num py-2 pr-3 text-right">{f.ondalik(o.xg, 2)}</td>}
              <td className="num py-2 text-right">{o.rating != null ? f.ondalik(o.rating, 2) : "—"}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

function GolTuruListesi({ turler, ad, renk }) {
  const { t } = useTranslation();
  const d = useDomain();
  const sayac = Object.entries(turler[ad]).sort((a, b) => b[1] - a[1]);
  const enCok = Math.max(1, ...sayac.map((x) => x[1]));

  return (
    <div>
      <p className="mb-1 text-xs text-muted">
        {t(`opponent.goalTypes.${ad}`, { total: turler[`${ad}_total`], known: turler[`${ad}_classified`] })}
      </p>
      {sayac.length === 0 ? <p className="text-sm text-muted">—</p> : (
        <ul className="space-y-1">
          {sayac.map(([tur, n]) => (
            <li key={tur} className="grid grid-cols-[minmax(0,7.5rem)_minmax(0,1fr)_1.5rem] items-center gap-2 text-sm">
              <span className="truncate">{d.goalType[tur] ?? tur}</span>
              <div className="h-1.5 rounded-full bg-panel-2" aria-hidden>
                <div className={clsx("h-full rounded-full", renk)} style={{ width: `${(100 * n) / enCok}%` }} />
              </div>
              <span className="num text-right">{n}</span>
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}

function GolTurleri({ turler }) {
  return (
    <div className="grid gap-5 sm:grid-cols-2">
      <GolTuruListesi turler={turler} ad="scored" renk="bg-chart-for" />
      <GolTuruListesi turler={turler} ad="conceded" renk="bg-chart-against" />
    </div>
  );
}

function Eksikler({ liste }) {
  const { t } = useTranslation();
  const f = useFormat();
  const d = useDomain();

  if (!liste.length) return <Empty>{t("opponent.noUnavailable")}</Empty>;

  return (
    <ul>
      {liste.map((u) => (
        <li key={u.player_id ?? u.name} className="grid grid-cols-[minmax(0,1fr)_auto] gap-3 border-b border-line py-2 text-sm">
          <span className="min-w-0">
            <span className="flex items-center gap-1.5">
              <HeartPulse className={clsx("size-3.5 shrink-0", u.type === "suspension" ? "text-muted" : "text-warn")} aria-hidden />
              {u.player_id ? <Link to={`/oyuncular/${u.player_id}`} className="truncate hover:text-accent">{u.name}</Link> : u.name}
            </span>
            <span className="block text-xs text-muted">{d.positionName(u)}</span>
          </span>
          <span className="text-right text-xs">
            <span className="block">{t(`opponent.absence.${u.type}`, { defaultValue: t("opponent.absence.other") })}</span>
            <span className="block text-muted">
              {u.until ? t("opponent.returnDate", { date: f.tarih(u.until) })
                : u.expected_return ? f.donus(u.expected_return) : t("opponent.returnUnknown")}
            </span>
          </span>
        </li>
      ))}
    </ul>
  );
}

function Sutlar({ sutlar }) {
  const { t } = useTranslation();
  const f = useFormat();

  if (!sutlar) return <Empty>{t("opponent.noShots")}</Empty>;

  return (
    <div className="grid gap-4 sm:grid-cols-2">
      {[["for", sutlar.xg_for], ["against", sutlar.xg_against]].map(([ad, xg]) => (
        <figure key={ad}>
          <ShotMap shots={sutlar[ad]} className="w-full" />
          <figcaption className="mt-1 text-xs text-muted">
            {t(`opponent.shots.${ad}`, {
              shots: sutlar[ad].length, goals: sutlar[ad].filter((s) => s.result === "Goal").length,
              xg: f.ondalik(xg, 1), matches: sutlar.matches,
            })}
          </figcaption>
        </figure>
      ))}
      <p className="text-xs text-muted sm:col-span-2">{t("player.shotCaption")}</p>
    </div>
  );
}

function Analiz({ id, son, benim, saha }) {
  const { t } = useTranslation();
  const q = useQuery({
    queryKey: ["opponent", id, son],
    queryFn: ({ signal }) => api.opponent(id, son, { signal }),
  });
  const oyun = useQuery({
    queryKey: ["opponent-play", id, son],
    queryFn: ({ signal }) => api.opponentPlay(id, son, { signal }),
  });

  if (q.isPending) return <Loading rows={8} />;
  if (q.isError) return <ErrorBox error={q.error} onRetry={() => q.refetch()} />;

  const { club, unavailable, analysis: a } = q.data;
  const kendisi = benim && benim.id === club.id;
  // İstatistik yoksa dört oyun yapısı paneli yerine tek not
  const oyunYok = oyun.data && !oyun.data.coverage.stats;

  return (
    <div className="space-y-10">
      <Baslik kulup={club} ozet={a?.summary} />

      {benim && !kendisi && (
        <Panel title={saha === "ev" ? t("opponent.predictionHome", { team: club.name }) : t("opponent.predictionAway", { team: club.name })}>
          <Tahmin benim={benim} rakip={club} saha={saha} />
        </Panel>
      )}

      <TaktikBolumu rakipId={club.id} benim={benim} saha={saha} son={son} />

      {benim && !kendisi && (
        <Panel title={t("tactics.lineupTitle")}><BizimDizilis benim={benim} rakipId={club.id} /></Panel>
      )}

      {!a ? <Empty>{t("opponent.noMatches")}</Empty> : (
        <div className="grid gap-10 lg:grid-cols-[minmax(0,1.3fr)_minmax(0,1fr)]">
          <div className="min-w-0 space-y-10">
            <Panel title={t("opponent.form")}><Form ozet={a.summary} /></Panel>
            <Panel title={a.probable_xi ? t("opponent.probableXiF", { formation: a.probable_xi.formation }) : t("opponent.probableXi")}>
              <MuhtemelOnbir xi={a.probable_xi} kapsam={a.coverage} />
            </Panel>
            {oyunYok ? (
              <Panel title={t("opponent.play.title")}><Empty>{t("opponent.play.noStats")}</Empty></Panel>
            ) : (
              <>
                <Panel title={t("opponent.play.shapeTitle")}><OrtalamaDizilis q={oyun} /></Panel>
                <Panel title={t("opponent.play.zonesTitle")}><Bolgeler q={oyun} /></Panel>
              </>
            )}
            <Panel title={t("opponent.keyPlayers")}><KilitOyuncular oyuncular={a.key_players} kapsam={a.coverage} /></Panel>
            <Panel title={t("opponent.shotMaps")}><Sutlar sutlar={a.shots} /></Panel>
          </div>
          <div className="min-w-0 space-y-10">
            <Panel title={t("opponent.unavailable")}><Eksikler liste={unavailable} /></Panel>
            <Panel title={t("physical.title")}><RakipFiziksel rakipId={club.id} benimId={benim && !kendisi ? benim.id : null} /></Panel>
            {!oyunYok && (
              <>
                <Panel title={t("opponent.play.playmakersTitle")}><KilitPasorler q={oyun} /></Panel>
                <Panel title={t("opponent.play.weakLinksTitle")}><ZayifHalkalar q={oyun} /></Panel>
              </>
            )}
            <Panel title={t("opponent.formations")}><Dizilisler satirlar={a.formations} /></Panel>
            <Panel title={t("opponent.goalTiming")}><GoalTiming timing={a.goal_timing} /></Panel>
            <Panel title={t("opponent.goalTypesTitle")}><GolTurleri turler={a.goal_types} /></Panel>
          </div>
        </div>
      )}
    </div>
  );
}

export default function OpponentPage() {
  const { t } = useTranslation();
  const [params, setParams] = useSearchParams();
  const [benim, setBenim] = useMyTeam();
  const rakip = params.get("rakip") ? Number(params.get("rakip")) : null;
  const son = MAC_SAYILARI.includes(Number(params.get("son"))) ? Number(params.get("son")) : 10;
  const saha = params.get("saha") === "dep" ? "dep" : "ev";
  const secim = "h-9 rounded-sm border border-line bg-panel px-2 text-sm text-text";

  function ayarla(anahtar, deger) {
    const yeni = new URLSearchParams(params);
    deger == null ? yeni.delete(anahtar) : yeni.set(anahtar, String(deger));
    setParams(yeni, { replace: true });
  }

  return (
    <div className="mx-auto max-w-6xl">
      <header className="mb-6">
        <h1 className="font-display text-4xl font-bold tracking-wide sm:text-5xl">{t("opponent.title")}</h1>
        <p className="mt-1 max-w-2xl text-muted">{t("opponent.subtitle")}</p>
      </header>

      <div className="mb-8 grid gap-4 border-b border-line pb-6 md:grid-cols-[minmax(0,1fr)_minmax(0,1fr)_auto_auto]">
        <div className="flex flex-col gap-1">
          <span className="text-xs text-muted">{t("opponent.pickOpponent")}</span>
          <ClubPicker onSelect={(id) => ayarla("rakip", id)} placeholder={t("opponent.clubPlaceholder")} label={t("opponent.pickOpponent")} />
        </div>
        <div className="flex flex-col gap-1">
          <span className="text-xs text-muted">{t("opponent.myTeam")}</span>
          {benim ? (
            <div className="flex h-9 items-center gap-2 rounded-sm border border-line bg-panel px-3 text-sm">
              <span className="flex-1 truncate">{benim.name}</span>
              <button type="button" onClick={() => setBenim(null)} aria-label={t("opponent.clearMyTeam")} title={t("opponent.clearMyTeam")}
                      className="text-muted hover:text-text">
                <X className="size-4" aria-hidden />
              </button>
            </div>
          ) : (
            <ClubPicker onSelect={(id, k) => setBenim({ id, name: k.name })} placeholder={t("opponent.myTeamPlaceholder")} label={t("opponent.myTeam")} />
          )}
        </div>
        <label className="flex flex-col gap-1">
          <span className="text-xs text-muted">{t("opponent.venue")}</span>
          <select value={saha} onChange={(e) => ayarla("saha", e.target.value === "ev" ? null : e.target.value)} className={secim}>
            <option value="ev">{t("opponent.weAreHome")}</option>
            <option value="dep">{t("opponent.weAreAway")}</option>
          </select>
        </label>
        <label className="flex flex-col gap-1">
          <span className="text-xs text-muted">{t("opponent.lastN")}</span>
          <select value={son} onChange={(e) => ayarla("son", e.target.value)} className={secim}>
            {MAC_SAYILARI.map((n) => <option key={n} value={n}>{t("opponent.nMatches", { count: n })}</option>)}
          </select>
        </label>
      </div>

      {rakip ? <Analiz id={rakip} son={son} benim={benim} saha={saha} /> : <Empty>{t("opponent.start")}</Empty>}
    </div>
  );
}
