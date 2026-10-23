import { useQuery } from "@tanstack/react-query";
import clsx from "clsx";
import { useTranslation } from "react-i18next";

import { api } from "../api/client";
import { DataLevel, ErrorBox, Loading, Panel } from "../components/ui";
import { useDomain, useFormat } from "../i18n";
import AsistanBolumu from "./AsistanBolumu";

const BOLGE_SIRASI = ["turkey", "top5", "europe2", "balkans", "south_america"];
const DURUM_RENGI = {
  ok: "text-accent", partial: "text-warn", failed: "text-danger", aborted: "text-warn", running: "text-level-b",
};

export default function DataHealthPage() {
  const { t } = useTranslation();
  const f = useFormat();
  const d = useDomain();

  const saglik = useQuery({
    queryKey: ["data-health"],
    queryFn: ({ signal }) => api.dataHealth({ signal }),
    refetchInterval: 60_000, // tarama sürerken sayfa kendini yeniler
  });

  function yas(gun) {
    if (gun == null) return t("data.neverOk");
    if (gun < 1 / 24) return t("data.justNow");
    if (gun < 1) return t("data.hoursAgo", { count: Math.round(gun * 24) });
    return t("data.daysAgo", { count: Math.round(gun) });
  }

  if (saglik.isPending) return <div className="mx-auto max-w-6xl"><Loading rows={8} /></div>;
  if (saglik.isError) return <div className="mx-auto max-w-6xl"><ErrorBox error={saglik.error} onRetry={() => saglik.refetch()} /></div>;

  const { summary, sources, leagues } = saglik.data;
  const bolgeler = BOLGE_SIRASI.map((b) => [d.region[b], leagues.filter((l) => l.region === b)]);

  return (
    <div className="mx-auto max-w-6xl space-y-10">
      <header>
        <h1 className="font-display text-4xl font-bold tracking-wide sm:text-5xl">{t("data.title")}</h1>
        <p className="mt-1 text-muted">
          {t("data.summary", { withData: summary.leagues_with_data, total: summary.leagues_total })}
          {summary.failed_last_run > 0 && t("data.failed", { count: summary.failed_last_run })}. {t("data.note")}
        </p>
      </header>

      <Panel title={t("data.leagues")}>
        <div className="space-y-8">
          {bolgeler.map(([ad, liste]) => (
            <div key={ad}>
              <h3 className="mb-2 text-sm text-muted">{ad}</h3>
              <div className="overflow-x-auto">
                <table className="w-full table-fixed text-left text-sm">
                  <colgroup>
                    <col />
                    <col className="w-28" />
                    <col className="hidden w-44 sm:table-column" />
                    <col className="hidden w-32 sm:table-column" />
                    <col className="w-32" />
                  </colgroup>
                  <thead>
                    <tr className="border-b border-line-strong text-xs text-muted">
                      <th scope="col" className="py-1.5 pr-3 font-medium">{t("data.colLeague")}</th>
                      <th scope="col" className="py-1.5 pr-3 text-right font-medium">{t("data.colActive")}</th>
                      <th scope="col" className="hidden py-1.5 pr-3 text-right font-medium sm:table-cell">{t("data.colMatched")}</th>
                      <th scope="col" className="hidden py-1.5 pr-3 text-right font-medium sm:table-cell">{t("data.colInjuries")}</th>
                      <th scope="col" className="py-1.5 text-right font-medium">{t("data.colLastSeen")}</th>
                    </tr>
                  </thead>
                  <tbody>
                    {liste.map((l) => (
                      <tr key={l.key} className={clsx("border-b border-line", !l.players && "text-muted")}>
                        <td className="py-2 pr-3">
                          <div className="flex min-w-0 items-center gap-2">
                            {l.data_level ? <DataLevel level={l.data_level} className="shrink-0" />
                              : <span className="size-5 shrink-0" title={t("data.notCovered")} />}
                            <span className="truncate">{l.name}</span>
                            <span className="hidden truncate text-xs text-muted md:inline">{f.ulke(l.country)}</span>
                          </div>
                        </td>
                        <td className="num py-2 pr-3 text-right text-base">{l.active_players ? f.sayi(l.active_players) : "—"}</td>
                        <td className="num hidden py-2 pr-3 text-right sm:table-cell">
                          {l.matched_players ? f.yuzde((100 * l.matched_players) / l.players) : "—"}
                        </td>
                        <td className="num hidden py-2 pr-3 text-right sm:table-cell">{l.injuries ? f.sayi(l.injuries) : "—"}</td>
                        <td className="py-2 text-right text-muted">{l.last_seen ? f.tarih(l.last_seen) : t("data.waiting")}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </div>
          ))}
        </div>
      </Panel>

      <Panel title={t("data.jobs")}>
        <div className="overflow-x-auto">
          <table className="w-full text-left text-sm">
            <thead>
              <tr className="border-b border-line-strong text-xs text-muted">
                <th scope="col" className="py-1.5 pr-3 font-medium">{t("data.colJob")}</th>
                <th scope="col" className="py-1.5 pr-3 font-medium">{t("data.colScope")}</th>
                <th scope="col" className="py-1.5 pr-3 font-medium">{t("data.colStatus")}</th>
                <th scope="col" className="py-1.5 pr-3 text-right font-medium">{t("data.colOkFailed")}</th>
                <th scope="col" className="py-1.5 text-right font-medium">{t("data.colLastOk")}</th>
              </tr>
            </thead>
            <tbody>
              {sources.map((s) => (
                <tr key={`${s.source}-${s.job}-${s.scope}`} className="border-b border-line">
                  <td className="py-2 pr-3">
                    {t(`data.source.${s.source}`, { defaultValue: s.source })}, {t(`data.job.${s.job}`, { defaultValue: s.job })}
                  </td>
                  <td className="py-2 pr-3 text-muted">{s.scope?.includes("/") ? t("data.dataset") : s.scope}</td>
                  <td className={clsx("py-2 pr-3", DURUM_RENGI[s.status])} title={s.message ?? undefined}>
                    {t(`data.status.${s.status}`, { defaultValue: s.status })}
                  </td>
                  <td className="num py-2 pr-3 text-right">
                    {f.sayi(s.items_ok)}{s.items_failed > 0 && <span className="text-danger"> / {f.sayi(s.items_failed)}</span>}
                  </td>
                  <td className={clsx("py-2 text-right", s.stale && s.status !== "running" ? "text-warn" : "text-muted")}>
                    {yas(s.age_days)}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </Panel>

      <AsistanBolumu />
    </div>
  );
}
