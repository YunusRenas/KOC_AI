import { useQuery } from "@tanstack/react-query";
import clsx from "clsx";
import { useState } from "react";
import { useTranslation } from "react-i18next";

import { api } from "../api/client";
import { Empty, ErrorBox, Loading, Panel } from "../components/ui";
import { useFormat } from "../i18n";

const GUNLER = [7, 30, 90];
const UYARI_NEDENLERI = new Set(["misunderstood", "wrong_number"]);
const baslik = "py-1.5 pr-3 font-medium";

function Ozet({ etiket, deger }) {
  return (
    <div>
      <div className="text-xs text-muted">{etiket}</div>
      <div className="num font-display text-2xl font-bold">{deger}</div>
    </div>
  );
}

function AnlasilmayanTablo({ satirlar }) {
  const { t } = useTranslation();
  const f = useFormat();

  return (
    <div className="overflow-x-auto">
      <table className="w-full text-left text-sm">
        <thead>
          <tr className="border-b border-line-strong text-xs text-muted">
            <th scope="col" className={baslik}>{t("data.assistant.colQuestion")}</th>
            <th scope="col" className={baslik}>{t("data.assistant.colDate")}</th>
            <th scope="col" className={baslik}>{t("data.assistant.guess")}</th>
            <th scope="col" className="py-1.5 font-medium">{t("data.assistant.colKind")}</th>
          </tr>
        </thead>
        <tbody>
          {satirlar.map((u, i) => (
            <tr key={i} className="border-b border-line">
              <td className="py-2 pr-3">{u.question}</td>
              <td className="whitespace-nowrap py-2 pr-3 text-muted">{f.tarih(u.at)}</td>
              <td className="whitespace-nowrap py-2 pr-3 text-muted">
                {u.intent ?? "—"}{u.confidence != null && ` (${f.yuzde(Math.round(u.confidence * 100))})`}
              </td>
              <td className={clsx("whitespace-nowrap py-2", u.kind === "unclear" ? "text-warn" : "text-muted")}>
                {t(`data.assistant.kind.${u.kind}`)}
              </td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

function BegenilmeyenTablo({ satirlar }) {
  const { t } = useTranslation();
  const f = useFormat();

  return (
    <div className="overflow-x-auto">
      <table className="w-full text-left text-sm">
        <thead>
          <tr className="border-b border-line-strong text-xs text-muted">
            <th scope="col" className={baslik}>{t("data.assistant.colQuestion")}</th>
            <th scope="col" className={baslik}>{t("data.assistant.colIntent")}</th>
            <th scope="col" className={baslik}>{t("data.assistant.colReason")}</th>
            <th scope="col" className={baslik}>{t("data.assistant.colNote")}</th>
            <th scope="col" className="py-1.5 font-medium">{t("data.assistant.colDate")}</th>
          </tr>
        </thead>
        <tbody>
          {satirlar.map((k, i) => (
            <tr key={i} className="border-b border-line">
              <td className="py-2 pr-3">{k.question}</td>
              <td className="whitespace-nowrap py-2 pr-3 text-muted">{k.intent ?? "—"}</td>
              <td className="whitespace-nowrap py-2 pr-3">
                {k.reason ? (
                  <span className={clsx("rounded-sm border px-1.5 py-0.5 text-xs",
                                        UYARI_NEDENLERI.has(k.reason) ? "border-warn text-warn" : "border-line text-muted")}>
                    {t(`assistant.reason.${k.reason}`)}
                  </span>
                ) : "—"}
              </td>
              <td className="py-2 pr-3 text-muted">{k.note ?? "—"}</td>
              <td className="whitespace-nowrap py-2 text-muted">{f.tarih(k.at)}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

// Veri sağlığı sayfasında asistan kayıtları: soru sayısı, anlaşılma oranı, 👍/👎, anlaşılmayan sorular,
// 👎 alan cevaplar. Niyet modeli yeniden eğitilirken anlaşılmayan sorular buradan okunur.
export default function AsistanBolumu() {
  const { t } = useTranslation();
  const f = useFormat();
  const [gun, setGun] = useState(30);
  const q = useQuery({ queryKey: ["assistant-stats", gun], queryFn: ({ signal }) => api.assistantStats(gun, { signal }) });

  const secim = (
    <div className="flex gap-1">
      {GUNLER.map((g) => (
        <button key={g} type="button" onClick={() => setGun(g)} aria-pressed={gun === g}
                className={clsx("rounded-sm border px-2 py-0.5 text-xs",
                                gun === g ? "border-accent text-text" : "border-line text-muted hover:text-text")}>
          {t("data.assistant.days", { n: g })}
        </button>
      ))}
    </div>
  );

  let icerik;
  if (q.isPending) icerik = <Loading rows={3} />;
  else if (q.isError) icerik = <ErrorBox error={q.error} onRetry={() => q.refetch()} />;
  else if (q.data.summary.questions === 0) icerik = <Empty>{t("data.assistant.empty")}</Empty>;
  else {
    const { summary: o, unclear, thumbs_down: kotu } = q.data;
    const yok = <p className="text-sm text-muted">{t("data.assistant.none")}</p>;
    icerik = (
      <div className="space-y-8">
        <div className="grid grid-cols-2 gap-4 sm:grid-cols-5">
          <Ozet etiket={t("data.assistant.questions")} deger={f.sayi(o.questions)} />
          <Ozet etiket={t("data.assistant.understood")}
                deger={f.yuzde(o.understood_pct == null ? null : Math.round(o.understood_pct * 100))} />
          <Ozet etiket="👍" deger={f.sayi(o.thumbs_up)} />
          <Ozet etiket="👎" deger={f.sayi(o.thumbs_down)} />
          <Ozet etiket={t("data.assistant.avgMs")} deger={o.avg_ms == null ? "—" : `${f.sayi(o.avg_ms)} ms`} />
        </div>

        <div>
          <h3 className="mb-2 font-semibold">{t("data.assistant.unclear")}</h3>
          {unclear.length ? <AnlasilmayanTablo satirlar={unclear} /> : yok}
        </div>

        <div>
          <h3 className="mb-2 font-semibold">{t("data.assistant.thumbsDown")}</h3>
          {kotu.length ? <BegenilmeyenTablo satirlar={kotu} /> : yok}
        </div>
      </div>
    );
  }

  return <Panel title={t("data.assistant.title")} action={secim}>{icerik}</Panel>;
}
