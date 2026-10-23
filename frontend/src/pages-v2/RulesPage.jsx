import { useQuery } from "@tanstack/react-query";
import clsx from "clsx";
import { AlertTriangle } from "lucide-react";
import { useState } from "react";
import { useTranslation } from "react-i18next";

import { api } from "../api/client";
import { Empty, ErrorBox, Loading, Panel } from "../components/ui";
import { KATEGORILER, kartKonusu } from "../lib/tactics";

// Öneri metnindeki {rakip.ad} gibi alanlar: motor gerçek değerle doldurur; burada vurgulu etiket
function Metin({ children }) {
  return children.split(/(\{[^}]+\})/).map((parca, i) =>
    parca.startsWith("{") ? <code key={i} className="rounded-[3px] bg-panel-2 px-1 text-xs text-accent">{parca.slice(1, -1)}</code> : parca);
}

function Durum({ durum }) {
  const { t } = useTranslation();
  return (
    <span className={clsx("inline-block rounded-[3px] border px-1.5 py-px text-xs",
                          durum === "onayli" ? "border-accent text-accent" : "border-line-strong text-muted")}>
      {t(`rules.status.${durum}`)}
    </span>
  );
}

export default function RulesPage() {
  const { t, i18n } = useTranslation();
  const dil = i18n.language === "en" ? "en" : "tr";
  const [kategori, setKategori] = useState("");
  const q = useQuery({ queryKey: ["tactics-rules"], queryFn: ({ signal }) => api.tacticsRules({ signal }) });

  if (q.isPending) return <div className="mx-auto max-w-6xl"><Loading rows={8} /></div>;
  if (q.isError) return <div className="mx-auto max-w-6xl"><ErrorBox error={q.error} onRetry={() => q.refetch()} /></div>;

  const { kurallar, kartlar, hatalar, sayilar } = q.data;
  const liste = kurallar.filter((r) => !kategori || r.kategori === kategori)
    .sort((a, b) => KATEGORILER.indexOf(a.kategori) - KATEGORILER.indexOf(b.kategori) || a.oncelik - b.oncelik);

  return (
    <div className="mx-auto max-w-6xl">
      <header className="mb-6">
        <h1 className="font-display text-4xl font-bold tracking-wide sm:text-5xl">{t("rules.title")}</h1>
        <p className="mt-1 max-w-2xl text-muted">{t("rules.subtitle")}</p>
        <p className="num mt-2 text-sm">{t("rules.counts", { total: sayilar.toplam, draft: sayilar.taslak, approved: sayilar.onayli })}</p>
      </header>

      {hatalar.length > 0 && (
        <div role="alert" className="mb-6 rounded-sm border border-warn/50 bg-warn/10 px-4 py-3 text-sm">
          <p className="flex items-center gap-2 font-medium"><AlertTriangle className="size-4 text-warn" aria-hidden /> {t("rules.errors", { count: hatalar.length })}</p>
          <ul className="mt-2 space-y-1">
            {hatalar.map((h, i) => <li key={i}><span className="font-mono text-xs">{h.dosya}{h.id ? ` · ${h.id}` : ""}</span>: {h.mesaj}</li>)}
          </ul>
        </div>
      )}

      <Panel title={t("rules.rulesTitle", { count: liste.length })}
             action={
               <label className="flex items-center gap-2 text-sm">
                 <span className="sr-only">{t("rules.filter")}</span>
                 <select value={kategori} onChange={(e) => setKategori(e.target.value)}
                         className="h-8 rounded-sm border border-line bg-panel px-2 text-sm text-text">
                   <option value="">{t("rules.allCategories")}</option>
                   {KATEGORILER.map((k) => <option key={k} value={k}>{t(`tactics.category.${k}`)}</option>)}
                 </select>
               </label>
             }>
        {liste.length === 0 ? <Empty>{t("rules.empty")}</Empty> : (
          <ul>
            {liste.map((r) => (
              <li key={r.id} className="border-b border-line py-3">
                <div className="flex flex-wrap items-center gap-2">
                  <h3 className="font-semibold">{r.baslik[dil]}</h3>
                  <Durum durum={r.durum} />
                  <span className="text-xs text-muted">
                    {t(`tactics.category.${r.kategori}`)} · {t(`rules.side.${r.taraf}`)} · {t("rules.priority", { n: r.oncelik })} · {t("rules.author", { name: r.yazar })}
                  </span>
                </div>
                <p className="mt-1.5 break-words font-mono text-xs text-muted">{t("rules.condition")}: {r.kosul}</p>
                <p className="mt-1 text-sm"><Metin>{r.oneri[dil]}</Metin></p>
                {Object.keys(r.dizilis_etkisi).length > 0 && (
                  <p className="mt-1 text-xs text-muted">
                    {t("rules.effect")}: {Object.entries(r.dizilis_etkisi).map(([d, p]) => `${d} +${Math.round(p * 100)}`).join(", ")}
                  </p>
                )}
              </li>
            ))}
          </ul>
        )}
      </Panel>

      <Panel className="mt-10" title={t("rules.cards", { count: kartlar.length })}>
        <ul className="grid gap-x-8 lg:grid-cols-2">
          {kartlar.map((k) => (
            <li key={k.id} className="border-b border-line py-3">
              <div className="flex flex-wrap items-center gap-2">
                <h3 className="font-semibold"><span className="num">{k.dizilis.join(" / ")}</span> · {kartKonusu(k, dil)}</h3>
                <Durum durum={k.durum} />
              </div>
              <p className="mt-1 text-sm text-muted">{k.metin[dil]}</p>
            </li>
          ))}
        </ul>
      </Panel>
    </div>
  );
}
