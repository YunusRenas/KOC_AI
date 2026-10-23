import { useQuery } from "@tanstack/react-query";
import clsx from "clsx";
import { AlertTriangle, BookOpen } from "lucide-react";
import { useEffect, useRef, useState } from "react";
import { useTranslation } from "react-i18next";
import { Link, useLocation } from "react-router";

import { api } from "../api/client";
import { LineupPitch } from "../components/pitch";
import { Empty, ErrorBox, Loading, Panel } from "../components/ui";
import { useFormat } from "../i18n";
import { KATEGORILER, yuvaKodu } from "../lib/tactics";

// Güven: renk + yazı (renge bağımlı değil)
const GUVEN_RENGI = { saglam: "border-accent text-accent", orta: "border-level-b text-level-b", az: "border-warn text-warn" };

function Rozet({ className, children }) {
  return <span className={clsx("inline-block rounded-[3px] border px-1.5 py-px text-xs leading-tight", className)}>{children}</span>;
}

function Oneri({ o }) {
  const { t } = useTranslation();

  return (
    <li className="border-b border-line py-3">
      <div className="flex flex-wrap items-center gap-2">
        <h4 className="font-semibold">{o.baslik}</h4>
        <Rozet className={GUVEN_RENGI[o.guven.seviye]}>{t(`tactics.confidence.${o.guven.seviye}`)}</Rozet>
        {o.durum === "taslak" && <Rozet className="border-line-strong text-muted">{t("tactics.draft")}</Rozet>}
      </div>
      <p className="mt-1.5 text-sm">{o.oneri}</p>
      <p className="mt-1 text-sm text-muted">
        <span className="font-medium text-text">{t("tactics.why")}:</span> {o.neden}{" "}
        <span className="whitespace-nowrap">({o.guven.metin})</span>
      </p>
    </li>
  );
}

function deger(v, f) {
  if (v === null || v === undefined) return "—";
  if (typeof v === "boolean") return v ? "✓" : "✗";
  if (typeof v === "number") return f.ondalik(v, Number.isInteger(v) ? 0 : 2);
  if (Array.isArray(v)) return v.join(", ") || "—";
  if (typeof v === "object") return Object.entries(v).map(([k, x]) => `${k}: ${f.ondalik(x, 2)}`).join(", ");
  return String(v);
}

function HamOlcumler({ sinyaller }) {
  const { t } = useTranslation();
  const f = useFormat();
  const satirlar = Object.entries(sinyaller).filter(([ad]) => ad.startsWith("rakip.") || ad.startsWith("biz.")).sort();

  return (
    <details className="mt-4 text-sm">
      <summary className="cursor-pointer text-muted hover:text-text">{t("tactics.rawSignals", { count: satirlar.length })}</summary>
      <div className="mt-2 overflow-x-auto">
        <table className="w-full min-w-[28rem] text-left">
          <thead>
            <tr className="border-b border-line-strong text-xs text-muted">
              <th scope="col" className="py-1.5 pr-3 font-medium">{t("tactics.colSignal")}</th>
              <th scope="col" className="py-1.5 pr-3 font-medium">{t("tactics.colValue")}</th>
              <th scope="col" className="py-1.5 text-right font-medium">{t("tactics.colSample")}</th>
            </tr>
          </thead>
          <tbody>
            {satirlar.map(([ad, s]) => (
              <tr key={ad} className="border-b border-line">
                <td className="py-1 pr-3 font-mono text-xs">{ad}</td>
                <td className="num py-1 pr-3">{deger(s.deger, f)}{s.etiket ? ` (${s.etiket})` : ""}</td>
                <td className="num py-1 text-right text-muted">{s.ornek}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </details>
  );
}

export function TaktikBolumu({ rakipId, benim, saha, son }) {
  const { t, i18n } = useTranslation();
  const konum = useLocation();
  const kok = useRef(null);
  const vs = benim && benim.id !== rakipId ? benim.id : null;
  const q = useQuery({
    queryKey: ["tactics", rakipId, vs, son, saha, i18n.language],
    queryFn: ({ signal }) => api.tactics(rakipId, { vs, last: son, lang: i18n.language, venue: saha }, { signal }),
  });

  // /rakip?rakip=ID#taktik (asistanın "tam rapor" bağlantısı): veri gelince bölüme kaydır
  useEffect(() => {
    if (q.isSuccess && konum.hash === "#taktik") kok.current?.scrollIntoView({ behavior: "smooth", block: "start" });
  }, [q.isSuccess, konum.hash]);

  let icerik;
  if (q.isPending) icerik = <Loading rows={4} />;
  else if (q.isError) icerik = <ErrorBox error={q.error} onRetry={() => q.refetch()} />;
  else if (q.data.neden === "mac_verisi_yok") icerik = <Empty>{t("tactics.noData")}</Empty>;
  else {
    const { oneriler, calismayanlar, hatalar, sinyaller } = q.data;
    const gruplar = KATEGORILER.map((k) => [k, oneriler.filter((o) => o.kategori === k)]).filter(([, l]) => l.length);
    icerik = (
      <>
        <p className="mb-3 text-sm text-muted">{vs ? t("tactics.withTeam", { team: benim.name }) : t("tactics.pickTeamHint")}</p>
        {hatalar.length > 0 && (
          <div role="alert" className="mb-4 flex gap-2 rounded-sm border border-warn/50 bg-warn/10 px-3 py-2 text-sm">
            <AlertTriangle className="mt-0.5 size-4 shrink-0 text-warn" aria-hidden />
            <span>{t("tactics.bookErrors", { count: hatalar.length })} <Link to="/kurallar" className="underline">{t("tactics.rulesLink")}</Link></span>
          </div>
        )}
        {gruplar.length === 0 ? <Empty>{t("tactics.noPattern")}</Empty> : (
          <div className="grid gap-x-10 gap-y-6 lg:grid-cols-2">
            {gruplar.map(([k, liste]) => (
              <section key={k} className="min-w-0">
                <h3 className="font-display text-sm font-semibold uppercase tracking-wider text-muted">{t(`tactics.category.${k}`)}</h3>
                <ul>{liste.map((o) => <Oneri key={o.id} o={o} />)}</ul>
              </section>
            ))}
          </div>
        )}
        {calismayanlar.length > 0 && (
          <details className="mt-4 text-sm">
            <summary className="cursor-pointer text-muted hover:text-text">{t("tactics.notRun", { count: calismayanlar.length })}</summary>
            <ul className="mt-2 space-y-1">
              {calismayanlar.map((c) => (
                <li key={c.id}>{c.baslik} <span className="font-mono text-xs text-muted">{c.eksik_sinyaller.join(", ")}</span></li>
              ))}
            </ul>
          </details>
        )}
        <HamOlcumler sinyaller={sinyaller} />
      </>
    );
  }

  return (
    <div ref={kok} id="taktik" className="scroll-mt-20">
      <Panel title={t("tactics.title")}
             action={<Link to="/kurallar" className="inline-flex items-center gap-1 text-xs text-muted hover:text-text">
               <BookOpen className="size-3.5" aria-hidden /> {t("tactics.rulesLink")}</Link>}>
        {icerik}
      </Panel>
    </div>
  );
}

function Yuvalar({ yuvalar }) {
  const { t, i18n } = useTranslation();
  const f = useFormat();

  return (
    <ol className="text-sm">
      {[...yuvalar].reverse().map((s) => (
        <li key={s.kod} className="grid grid-cols-[3.5rem_minmax(0,1fr)_auto] items-baseline gap-2 border-b border-line py-1.5">
          <span className="font-display text-xs text-muted">{yuvaKodu(s, i18n.language)}</span>
          <span className="min-w-0">
            {s.oyuncu ? <Link to={`/oyuncular/${s.oyuncu.player_id}`} className="hover:text-accent">{s.oyuncu.name}</Link>
              : <span className="text-warn">{t("tactics.emptySlot")}</span>}
            {s.yedekler.length > 0 && (
              <span className="block truncate text-xs text-muted">{t("tactics.subs", { names: s.yedekler.map((y) => y.name).join(", ") })}</span>
            )}
          </span>
          <span className={clsx("num text-xs", s.zayif ? "text-warn" : "text-muted")}>
            {f.yuzde(Math.round(s.uyum * 100))}{s.zayif ? ` · ${t("tactics.weak")}` : ""}
          </span>
        </li>
      ))}
    </ol>
  );
}

export function BizimDizilis({ benim, rakipId }) {
  const { t, i18n } = useTranslation();
  const f = useFormat();
  const [secili, setSecili] = useState(0);
  const vs = rakipId && rakipId !== benim.id ? rakipId : null;
  const q = useQuery({
    queryKey: ["lineup", benim.id, vs, i18n.language],
    queryFn: ({ signal }) => api.tacticsLineup(benim.id, { vs, lang: i18n.language }, { signal }),
  });

  if (q.isPending) return <Loading rows={6} />;
  if (q.isError) return <ErrorBox error={q.error} onRetry={() => q.refetch()} />;

  const { oneriler, mevcut, kurallar } = q.data;
  if (!oneriler.length) return <Empty>{t("tactics.noSquad")}</Empty>;
  const d = oneriler[Math.min(secili, oneriler.length - 1)];
  const yuzde = (p) => f.yuzde(Math.round(p * 100));
  const oyuncular = d.yuvalar.map((s) => ({
    player_ref: s.kod, name: s.oyuncu?.name ?? "—", x: s.x, y: s.y, confidence: s.zayif ? 0 : 1,
    title: t("tactics.slotTitle", { slot: yuvaKodu(s, i18n.language), name: s.oyuncu?.name ?? t("tactics.emptySlot"), pct: yuzde(s.uyum) }),
  }));

  return (
    <div>
      <div role="tablist" aria-label={t("tactics.lineupTitle")} className="mb-4 flex flex-wrap gap-2">
        {oneriler.map((o, i) => (
          <button key={o.dizilis} type="button" role="tab" aria-selected={i === secili} onClick={() => setSecili(i)}
                  className={clsx("rounded-sm border px-3 py-1.5 text-sm", i === secili ? "border-accent text-accent" : "border-line hover:border-line-strong")}>
            <span className="num">{o.dizilis}</span> <span className="text-xs text-muted">{yuzde(o.puan)}</span>
          </button>
        ))}
      </div>
      <div className="grid gap-4 sm:grid-cols-[minmax(0,15rem)_minmax(0,1fr)]">
        <figure>
          <LineupPitch players={oyuncular} className="w-full" />
          <figcaption className="mt-1 text-xs text-muted">{t("tactics.pitchCaption")}</figcaption>
        </figure>
        <div className="min-w-0">
          <p className="mb-2 text-sm">
            {t("tactics.squadFit", { pct: yuzde(d.kadro_puani) })}
            {d.kural_etkisi !== 0 && <> · {t("tactics.ruleEffect", { pct: `${d.kural_etkisi > 0 ? "+" : "−"}${f.ondalik(Math.abs(d.kural_etkisi) * 100, 0)}` })}</>}
          </p>
          {mevcut && mevcut.dizilis !== oneriler[0].dizilis && (
            <p className="mb-2 text-sm text-muted">{t("tactics.current", { formation: mevcut.dizilis, pct: yuzde(mevcut.puan) })}</p>
          )}
          <Yuvalar yuvalar={d.yuvalar} />
        </div>
      </div>
      {kurallar.length > 0 && (
        <div className="mt-4 text-sm">
          <p className="font-medium">{t("tactics.lineupRules")}</p>
          <ul className="mt-1 list-disc pl-5 text-muted">
            {kurallar.map((k) => <li key={k.id}>{k.baslik}: {k.neden}</li>)}
          </ul>
        </div>
      )}
      <p className="mt-3 text-xs text-muted">{q.data.not[i18n.language === "en" ? "en" : "tr"]}</p>
    </div>
  );
}
