import { useQuery } from "@tanstack/react-query";
import { useTranslation } from "react-i18next";

import { api } from "../api/client";
import { Empty, ErrorBox, Loading } from "../components/ui";
import { useFormat } from "../i18n";

function Deger({ etiket, deger, alt }) {
  return (
    <div>
      <dt className="text-xs text-muted">{etiket}</dt>
      <dd className="num text-lg">{deger}</dd>
      {alt && <dd className="text-xs text-muted">{alt}</dd>}
    </div>
  );
}

function Ozet({ v, baslik }) {
  const { t } = useTranslation();
  const f = useFormat();

  return (
    <div>
      {baslik && <p className="mb-1 text-xs font-semibold text-muted">{baslik}</p>}
      <dl className="grid grid-cols-3 gap-3">
        <Deger etiket={t("physical.kmPerMatch")} deger={`${f.ondalik(v.km_per_match, 1)} km`}
               alt={t("physical.rank", { rank: v.rank, n: v.league_teams })} />
        <Deger etiket={t("physical.sprintsPerMatch")} deger={f.ondalik(v.sprints_per_match, 0)} />
        {v.sprint_km_per_match != null && <Deger etiket={t("physical.sprintKmPerMatch")} deger={`${f.ondalik(v.sprint_km_per_match, 1)} km`} />}
      </dl>
    </div>
  );
}

// Rakibin maç başı koşusu, lig sırası, son maçlar (biz / rakip km); kendi takım da verili ligdeyse yanında
export default function RakipFiziksel({ rakipId, benimId }) {
  const { t } = useTranslation();
  const f = useFormat();
  const q = useQuery({
    queryKey: ["opponent-physical", rakipId, benimId ?? null],
    queryFn: ({ signal }) => api.opponentPhysical(rakipId, benimId, { signal }),
  });

  if (q.isPending) return <Loading rows={3} />;
  if (q.isError) return <ErrorBox error={q.error} onRetry={() => q.refetch()} />;

  const { team, mine } = q.data;
  if (!team) return <Empty>{t("physical.noData")}</Empty>;

  return (
    <div className="space-y-4">
      <Ozet v={team} baslik={mine ? `${t("physical.them")} · ${team.competition_name ?? ""} ${team.season_label}` : null} />
      {mine && <Ozet v={mine} baslik={`${t("physical.ours")} · ${mine.competition_name ?? ""} ${mine.season_label}`} />}
      {team.last5.length > 0 && <table className="w-full text-sm">
        <thead className="text-left text-xs text-muted">
          <tr>
            <th className="py-1 pr-3 font-normal">{t("physical.date")}</th>
            <th className="py-1 pr-3 font-normal">{t("physical.opponent")}</th>
            <th className="py-1 pr-3 text-right font-normal">{t("physical.km")}</th>
            <th className="py-1 text-right font-normal">{t("physical.opponent")} {t("physical.km")}</th>
          </tr>
        </thead>
        <tbody className="divide-y divide-line/50">
          {team.last5.map((m) => (
            <tr key={`${m.date}-${m.opponent}`}>
              <td className="whitespace-nowrap py-1.5 pr-3">{f.gunAy(m.date)}</td>
              <td className="max-w-[9rem] truncate py-1.5 pr-3" title={m.opponent ?? ""}>{m.opponent ?? "—"}</td>
              <td className="num py-1.5 pr-3 text-right">{f.ondalik(m.km, 1)}</td>
              <td className="num py-1.5 text-right">{m.opponent_km == null ? "—" : f.ondalik(m.opponent_km, 1)}</td>
            </tr>
          ))}
        </tbody>
      </table>}
      {team.basis === "season_totals" && <p className="text-xs text-muted">{t("physical.seasonTotalsNote", { coverage: Math.round((team.coverage ?? 1) * 100) })}</p>}
      <p className="text-xs text-muted">{t("physical.basis", { count: team.matches, league: team.competition_name ?? "", season: team.season_label })}</p>
    </div>
  );
}
