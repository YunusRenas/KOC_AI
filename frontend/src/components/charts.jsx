import { useTranslation } from "react-i18next";
import { Area, AreaChart, CartesianGrid, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";

import { useFormat } from "../i18n";

function DegerIpucu({ active, payload }) {
  const f = useFormat();

  if (!active || !payload?.length) return null;
  const v = payload[0].payload;

  return (
    <div className="rounded-sm border border-line bg-panel px-3 py-2 text-sm shadow-lg">
      <div className="num text-base">{f.euro(v.value_eur)}</div>
      <div className="text-xs text-muted">{f.tarih(v.date)}{v.club_name ? `, ${v.club_name}` : ""}</div>
    </div>
  );
}

export function ValueChart({ values }) {
  const { t } = useTranslation();
  const f = useFormat();
  const veri = values.map((v) => ({ ...v, t: new Date(v.date).getTime() }));

  // Her yılın 1 Ocak'ı bir işaret: aynı yıl eksende iki kez görünmesin
  const ilkYil = new Date(veri[0]?.t).getFullYear() + 1;
  const sonYil = new Date(veri.at(-1)?.t).getFullYear();
  const adim = sonYil - ilkYil > 8 ? 2 : 1;
  const yillar = [];
  for (let y = ilkYil; y <= sonYil; y += adim) yillar.push(new Date(y, 0, 1).getTime());

  return (
    <div className="h-56" role="img"
         aria-label={t("charts.valueAria", { from: f.euro(veri[0]?.value_eur), to: f.euro(veri.at(-1)?.value_eur) })}>
      <ResponsiveContainer width="100%" height="100%">
        <AreaChart data={veri} margin={{ top: 8, right: 8, bottom: 0, left: 0 }}>
          <defs>
            <linearGradient id="degerDolgu" x1="0" y1="0" x2="0" y2="1">
              <stop offset="0%" stopColor="var(--accent)" stopOpacity={0.28} />
              <stop offset="100%" stopColor="var(--accent)" stopOpacity={0} />
            </linearGradient>
          </defs>
          <CartesianGrid stroke="var(--line)" vertical={false} />
          <XAxis dataKey="t" type="number" scale="time" domain={["dataMin", "dataMax"]} ticks={yillar}
                 tickFormatter={(x) => new Date(x).getFullYear()} stroke="var(--muted)"
                 tick={{ fontSize: 12 }} tickLine={false} axisLine={false} />
          <YAxis tickFormatter={f.euro} stroke="var(--muted)" tick={{ fontSize: 12 }} width={72}
                 tickLine={false} axisLine={false} />
          <Tooltip content={<DegerIpucu />} cursor={{ stroke: "var(--line-strong)" }} />
          <Area type="stepAfter" dataKey="value_eur" stroke="var(--accent)" strokeWidth={2}
                fill="url(#degerDolgu)" isAnimationActive={false} />
        </AreaChart>
      </ResponsiveContainer>
    </div>
  );
}

function reytingRengi(r) {
  if (r >= 7.5) return "var(--accent)";
  if (r >= 6.5) return "var(--level-b)";
  return "var(--warn)";
}

// Son maçların reyting şeridi: soldan sağa eskiden yeniye. Reyting yoksa ince çizgi.
export function RatingStrip({ matches }) {
  const { t } = useTranslation();
  const f = useFormat();
  const sirali = [...matches].reverse();
  const reytingli = sirali.filter((m) => m.rating != null);
  const ortalama = reytingli.length ? reytingli.reduce((top, m) => top + m.rating, 0) / reytingli.length : null;

  return (
    <div>
      <div className="flex h-24 items-end gap-[3px]" role="img"
           aria-label={ortalama ? t("charts.ratingAria", { count: reytingli.length, avg: f.ondalik(ortalama, 2) }) : t("charts.noRatingAria")}>
        {sirali.map((m) => {
          const oynadi = m.minutes > 0;
          const yukseklik = m.rating != null ? Math.max(6, ((m.rating - 5) / 5) * 100) : oynadi ? 6 : 3;

          return (
            <div key={m.match_id} className="group relative flex h-full flex-1 items-end">
              <div
                className="w-full rounded-t-[1px]"
                style={{
                  height: `${yukseklik}%`,
                  minHeight: 2,
                  background: m.rating != null ? reytingRengi(m.rating) : oynadi ? "var(--line-strong)" : "var(--line)",
                }}
              />
              <div className="pointer-events-none absolute bottom-full left-1/2 z-10 mb-1 hidden -translate-x-1/2 whitespace-nowrap rounded-sm border border-line bg-panel px-2 py-1 text-xs group-hover:block">
                {f.gunAy(m.date)}, {m.league ?? t("charts.unknownCompetition")}:{" "}
                {oynadi ? t("charts.minutes", { count: m.minutes }) : t("charts.didNotPlay")}
                {m.rating != null && t("charts.ratingN", { value: f.ondalik(m.rating, 1) })}
                {m.goals ? t("charts.goalsN", { count: m.goals }) : ""}
                {m.assists ? t("charts.assistsN", { count: m.assists }) : ""}
              </div>
            </div>
          );
        })}
      </div>
      <div className="mt-2 flex flex-wrap items-center gap-x-4 gap-y-1 text-xs text-muted">
        {ortalama != null && (
          <span>{t("charts.average")} <span className="num text-sm text-text">{f.ondalik(ortalama, 2)}</span></span>
        )}
        <span className="flex items-center gap-1.5"><i className="inline-block size-2.5 bg-accent" /> {f.ondalik(7.5, 1)}+</span>
        <span className="flex items-center gap-1.5"><i className="inline-block size-2.5 bg-level-b" /> {f.ondalik(6.5, 1)}–{f.ondalik(7.5, 1)}</span>
        <span className="flex items-center gap-1.5"><i className="inline-block size-2.5 bg-warn" /> {t("charts.below")}</span>
        <span className="flex items-center gap-1.5"><i className="inline-block size-2.5 bg-line-strong" /> {t("charts.noRating")}</span>
      </div>
    </div>
  );
}

// Yüzdelik dilim çubuğu (aynı pozisyondaki oyunculara göre)
export function PercentileBar({ label, value, per90, pct, birim }) {
  const { t } = useTranslation();
  const f = useFormat();
  const renk = pct >= 75 ? "var(--accent)" : pct >= 40 ? "var(--level-b)" : "var(--warn)";

  return (
    <div className="grid grid-cols-[minmax(0,1fr)_auto] items-baseline gap-x-3 py-1.5">
      <span className="truncate text-sm">{label}</span>
      <span className="num text-sm">
        {per90 != null && !birim ? f.ondalik(per90, 2) : f.ondalik(value, 1)}
        {birim}
        <span className="ml-1 text-xs text-muted">{per90 != null && !birim ? "/90" : ""}</span>
      </span>
      <div className="col-span-2 mt-1 h-1.5 rounded-full bg-panel-2" aria-hidden>
        <div className="h-full rounded-full" style={{ width: `${Math.max(2, pct ?? 0)}%`, background: renk }} />
      </div>
      <span className="sr-only">{t("player.percentile", { value: Math.round(pct ?? 0) })}</span>
    </div>
  );
}
