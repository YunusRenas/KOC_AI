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

// Gol zamanlaması: 15 dakikalık dilimler, atılan goller çizginin üstünde, yenenler altında.
// timing: { bins: [[1,15],...], scored: [..], conceded: [..] }
export function GoalTiming({ timing }) {
  const { t } = useTranslation();
  const enCok = Math.max(1, ...timing.scored, ...timing.conceded);
  const dilimAdi = ([a, b]) => (b === 45 || b === 90 ? `${a}–${b}+` : `${a}–${b}`);
  const ozet = timing.bins.map((b, i) => `${dilimAdi(b)}: ${timing.scored[i]}/${timing.conceded[i]}`).join(", ");
  const yukseklik = (n) => `${n ? Math.max(6, (100 * n) / enCok) : 0}%`;

  return (
    <div>
      <div className="grid grid-cols-6 gap-[2px]" role="img" aria-label={t("charts.goalTimingAria", { list: ozet })}>
        {timing.bins.map((b, i) => (
          <div key={b[0]} className="group relative flex flex-col items-center">
            <span className="num h-4 text-xs">{timing.scored[i] || ""}</span>
            <div className="flex h-16 w-full items-end justify-center">
              <div className="w-3/5 rounded-t-[4px] bg-chart-for" style={{ height: yukseklik(timing.scored[i]) }} />
            </div>
            <div className="h-px w-full bg-line-strong" />
            <div className="flex h-16 w-full items-start justify-center">
              <div className="w-3/5 rounded-b-[4px] bg-chart-against" style={{ height: yukseklik(timing.conceded[i]) }} />
            </div>
            <span className="num h-4 text-xs">{timing.conceded[i] || ""}</span>
            <span className="mt-1 text-[11px] text-muted">{dilimAdi(b)}</span>
            <div className="pointer-events-none absolute bottom-full left-1/2 z-10 mb-1 hidden -translate-x-1/2 whitespace-nowrap rounded-sm border border-line bg-panel px-2 py-1 text-xs group-hover:block">
              {t("charts.goalTimingTip", { range: dilimAdi(b), scored: timing.scored[i], conceded: timing.conceded[i] })}
            </div>
          </div>
        ))}
      </div>
      <div className="mt-2 flex flex-wrap gap-x-4 gap-y-1 text-xs text-muted">
        <span className="flex items-center gap-1.5"><i className="inline-block size-2.5 rounded-[2px] bg-chart-for" /> {t("charts.scored")}</span>
        <span className="flex items-center gap-1.5"><i className="inline-block size-2.5 rounded-[2px] bg-chart-against" /> {t("charts.conceded")}</span>
      </div>
    </div>
  );
}
