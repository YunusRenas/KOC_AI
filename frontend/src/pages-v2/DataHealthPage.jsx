import { useQuery } from "@tanstack/react-query";
import clsx from "clsx";

import { api } from "../api/client";
import { DataLevel, ErrorBox, Loading, Panel } from "../components/ui";
import { BOLGE, tarih } from "../lib/format";

const KAYNAK = { kaggle_tm: "Kaggle", transfermarkt: "Transfermarkt", fotmob: "FotMob", loader: "Yükleme" };
const IS = {
  download: "indirme", squads: "kadrolar", players: "oyuncu sayfaları", injuries: "sakatlıklar",
  core: "veritabanı", kaggle_history: "Kaggle geçmişi",
};
const DURUM = {
  ok: ["Başarılı", "text-accent"],
  partial: ["Kısmen", "text-warn"],
  failed: ["Başarısız", "text-danger"],
  aborted: ["Yarıda kesildi", "text-warn"],
  running: ["Çalışıyor", "text-level-b"],
};

function yas(gun) {
  if (gun == null) return "hiç başarılı olmadı";
  if (gun < 1 / 24) return "az önce";
  if (gun < 1) return `${Math.round(gun * 24)} saat önce`;
  return `${Math.round(gun)} gün önce`;
}

export default function DataHealthPage() {
  const saglik = useQuery({
    queryKey: ["data-health"],
    queryFn: ({ signal }) => api.dataHealth({ signal }),
    refetchInterval: 60_000, // tarama sürerken sayfa kendini yeniler
  });

  if (saglik.isPending) return <div className="mx-auto max-w-6xl"><Loading rows={8} /></div>;
  if (saglik.isError) return <div className="mx-auto max-w-6xl"><ErrorBox error={saglik.error} onRetry={() => saglik.refetch()} /></div>;

  const { summary, sources, leagues } = saglik.data;
  const bolgeler = Object.entries(BOLGE).map(([k, ad]) => [ad, leagues.filter((l) => l.region === k)]);

  return (
    <div className="mx-auto max-w-6xl space-y-10">
      <header>
        <h1 className="font-display text-4xl font-bold tracking-wide sm:text-5xl">Veri sağlığı</h1>
        <p className="mt-1 text-muted">
          {summary.leagues_with_data} / {summary.leagues_total} ligde veri var
          {summary.failed_last_run > 0 && `, ${summary.failed_last_run} işin son çalışması başarısız`}.
          {" "}“İki kaynakta eşleşen” FotMob verisi yüklenince dolar. Sayfa dakikada bir yenilenir.
        </p>
      </header>

      <Panel title="Ligler">
        <div className="space-y-8">
          {bolgeler.map(([ad, liste]) => (
            <div key={ad}>
              <h3 className="mb-2 text-sm text-muted">{ad}</h3>
              <div className="overflow-x-auto">
                <table className="w-full table-fixed text-left text-sm">
                  <colgroup>
                    <col />
                    <col className="w-28" />
                    <col className="hidden w-40 sm:table-column" />
                    <col className="hidden w-32 sm:table-column" />
                    <col className="w-32" />
                  </colgroup>
                  <thead>
                    <tr className="border-b border-line-strong text-xs text-muted">
                      <th scope="col" className="py-1.5 pr-3 font-medium">Lig</th>
                      <th scope="col" className="py-1.5 pr-3 text-right font-medium">Aktif oyuncu</th>
                      <th scope="col" className="hidden py-1.5 pr-3 text-right font-medium sm:table-cell">İki kaynakta eşleşen</th>
                      <th scope="col" className="hidden py-1.5 pr-3 text-right font-medium sm:table-cell">Sakatlık kaydı</th>
                      <th scope="col" className="py-1.5 text-right font-medium">Son görülme</th>
                    </tr>
                  </thead>
                  <tbody>
                    {liste.map((l) => (
                      <tr key={l.key} className={clsx("border-b border-line", !l.players && "text-muted")}>
                        <td className="py-2 pr-3">
                          <div className="flex min-w-0 items-center gap-2">
                            {l.data_level ? <DataLevel level={l.data_level} className="shrink-0" />
                              : <span className="size-5 shrink-0" title="FotMob bu ligi kapsamıyor" />}
                            <span className="truncate">{l.name}</span>
                            <span className="hidden truncate text-xs text-muted md:inline">{l.country}</span>
                          </div>
                        </td>
                        <td className="num py-2 pr-3 text-right text-base">{l.active_players || "—"}</td>
                        <td className="num hidden py-2 pr-3 text-right sm:table-cell">
                          {l.matched_players ? `%${Math.round((100 * l.matched_players) / l.players)}` : "—"}
                        </td>
                        <td className="num hidden py-2 pr-3 text-right sm:table-cell">{l.injuries || "—"}</td>
                        <td className="py-2 text-right text-muted">{l.last_seen ? tarih(l.last_seen) : "veri bekleniyor"}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </div>
          ))}
        </div>
      </Panel>

      <Panel title="Toplama işleri">
        <div className="overflow-x-auto">
          <table className="w-full text-left text-sm">
            <thead>
              <tr className="border-b border-line-strong text-xs text-muted">
                <th scope="col" className="py-1.5 pr-3 font-medium">İş</th>
                <th scope="col" className="py-1.5 pr-3 font-medium">Kapsam</th>
                <th scope="col" className="py-1.5 pr-3 font-medium">Son durum</th>
                <th scope="col" className="py-1.5 pr-3 text-right font-medium">Başarılı / hata</th>
                <th scope="col" className="py-1.5 text-right font-medium">Son başarılı</th>
              </tr>
            </thead>
            <tbody>
              {sources.map((s) => {
                const [durumAdi, renk] = DURUM[s.status] ?? [s.status, ""];

                return (
                  <tr key={`${s.source}-${s.job}-${s.scope}`} className="border-b border-line">
                    <td className="py-2 pr-3">{KAYNAK[s.source] ?? s.source}, {IS[s.job] ?? s.job}</td>
                    <td className="py-2 pr-3 text-muted">{s.scope?.includes("/") ? "veri seti" : s.scope}</td>
                    <td className={clsx("py-2 pr-3", renk)} title={s.message ?? undefined}>{durumAdi}</td>
                    <td className="num py-2 pr-3 text-right">
                      {s.items_ok}{s.items_failed > 0 && <span className="text-danger"> / {s.items_failed}</span>}
                    </td>
                    <td className={clsx("py-2 text-right", s.stale && s.status !== "running" ? "text-warn" : "text-muted")}>
                      {yas(s.age_days)}
                    </td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        </div>
      </Panel>
    </div>
  );
}
