import { useQuery } from "@tanstack/react-query";
import { useTranslation } from "react-i18next";

import { api } from "../api/client";
import { ErrorBox, Panel } from "../components/ui";
import { useFormat } from "../i18n";

// Oyuncunun koşu verisi olan son maçları (şimdilik yalnız Premier Lig). Veri yoksa panel çizilmez.
export default function KosuMaclari({ playerId }) {
  const { t } = useTranslation();
  const f = useFormat();
  const q = useQuery({
    queryKey: ["player", playerId, "physical-matches"],
    queryFn: ({ signal }) => api.playerPhysicalMatches(playerId, { signal }),
  });

  if (q.isPending) return null;
  if (q.isError) return <Panel title={t("physical.last5")}><ErrorBox error={q.error} onRetry={() => q.refetch()} /></Panel>;

  const maclar = q.data.matches;
  if (!maclar.length) return null;

  return (
    <Panel title={t("physical.last5")}>
      <div className="overflow-x-auto">
        <table className="w-full text-sm">
          <thead className="text-left text-xs text-muted">
            <tr>
              <th className="py-1 pr-3 font-normal">{t("physical.date")}</th>
              <th className="py-1 pr-3 font-normal">{t("physical.opponent")}</th>
              <th className="py-1 pr-3 text-right font-normal">{t("physical.minutes")}</th>
              <th className="py-1 pr-3 text-right font-normal">{t("physical.km")}</th>
              <th className="py-1 pr-3 text-right font-normal">{t("physical.sprints")}</th>
              <th className="py-1 text-right font-normal">{t("physical.topSpeed")}</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-line/50">
            {maclar.map((m) => (
              <tr key={`${m.date}-${m.opponent}`}>
                <td className="whitespace-nowrap py-1.5 pr-3">{f.gunAy(m.date)}</td>
                <td className="max-w-[10rem] truncate py-1.5 pr-3" title={m.opponent ?? ""}>{m.opponent ?? "—"}</td>
                <td className="num py-1.5 pr-3 text-right">{f.sayi(m.minutes)}</td>
                <td className="num py-1.5 pr-3 text-right">{f.ondalik(m.distance / 1000, 1)}</td>
                <td className="num py-1.5 pr-3 text-right">{f.sayi(m.sprints)}</td>
                <td className="num whitespace-nowrap py-1.5 text-right">
                  {m.top_speed == null ? "—" : `${f.ondalik(m.top_speed, 1)} ${t("player.kmh")}`}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      <p className="mt-2 text-xs text-muted">{t("physical.sourceNote")}</p>
    </Panel>
  );
}
