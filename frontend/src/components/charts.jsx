import { Area, AreaChart, CartesianGrid, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";

import { euro, gunAy, ondalik, tarih } from "../lib/format";

function DegerIpucu({ active, payload }) {
  if (!active || !payload?.length) return null;
  const d = payload[0].payload;

  return (
    <div className="rounded-sm border border-line bg-panel px-3 py-2 text-sm shadow-lg">
      <div className="num text-base">{euro(d.value_eur)}</div>
      <div className="text-xs text-muted">{tarih(d.date)}{d.club_name ? `, ${d.club_name}` : ""}</div>
    </div>
  );
}

export function ValueChart({ values }) {
  const veri = values.map((v) => ({ ...v, t: new Date(v.date).getTime() }));

  // Her yılın 1 Ocak'ı bir işaret: aynı yıl eksende iki kez görünmesin
  const ilkYil = new Date(veri[0]?.t).getFullYear() + 1;
  const sonYil = new Date(veri.at(-1)?.t).getFullYear();
  const adim = sonYil - ilkYil > 8 ? 2 : 1;
  const yillar = [];
  for (let y = ilkYil; y <= sonYil; y += adim) yillar.push(new Date(y, 0, 1).getTime());

  return (
    <div className="h-56" role="img"
         aria-label={`Piyasa değeri ${euro(veri[0]?.value_eur)} → ${euro(veri.at(-1)?.value_eur)}`}>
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
                 tickFormatter={(t) => new Date(t).getFullYear()} stroke="var(--muted)"
                 tick={{ fontSize: 12 }} tickLine={false} axisLine={false} />
          <YAxis tickFormatter={euro} stroke="var(--muted)" tick={{ fontSize: 12 }} width={72}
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
  const sirali = [...matches].reverse();
  const reytingli = sirali.filter((m) => m.rating != null);
  const ortalama = reytingli.length ? reytingli.reduce((t, m) => t + m.rating, 0) / reytingli.length : null;

  return (
    <div>
      <div className="flex h-24 items-end gap-[3px]" role="img"
           aria-label={ortalama ? `Son ${reytingli.length} maç ortalama reyting ${ondalik(ortalama, 2)}` : "Reyting verisi yok"}>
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
                {gunAy(m.date)}, {m.league ?? "turnuva bilinmiyor"}: {oynadi ? `${m.minutes} dk` : "oynamadı"}
                {m.rating != null && `, reyting ${ondalik(m.rating, 1)}`}
                {m.goals ? `, ${m.goals} gol` : ""}{m.assists ? `, ${m.assists} asist` : ""}
              </div>
            </div>
          );
        })}
      </div>
      <div className="mt-2 flex flex-wrap items-center gap-x-4 gap-y-1 text-xs text-muted">
        {ortalama != null && <span>Ortalama <span className="num text-sm text-text">{ondalik(ortalama, 2)}</span></span>}
        <span className="flex items-center gap-1.5"><i className="inline-block size-2.5 bg-accent" /> 7,5+</span>
        <span className="flex items-center gap-1.5"><i className="inline-block size-2.5 bg-level-b" /> 6,5–7,5</span>
        <span className="flex items-center gap-1.5"><i className="inline-block size-2.5 bg-warn" /> 6,5 altı</span>
        <span className="flex items-center gap-1.5"><i className="inline-block size-2.5 bg-line-strong" /> reyting yok</span>
      </div>
    </div>
  );
}

// Yüzdelik dilim çubuğu (aynı pozisyondaki oyunculara göre)
export function PercentileBar({ label, value, per90, pct, birim }) {
  const renk = pct >= 75 ? "var(--accent)" : pct >= 40 ? "var(--level-b)" : "var(--warn)";

  return (
    <div className="grid grid-cols-[minmax(0,1fr)_auto] items-baseline gap-x-3 py-1.5">
      <span className="truncate text-sm">{label}</span>
      <span className="num text-sm">
        {per90 != null && !birim ? ondalik(per90, 2) : ondalik(value, 1)}
        {birim}
        <span className="ml-1 text-xs text-muted">{per90 != null && !birim ? "/90" : ""}</span>
      </span>
      <div className="col-span-2 mt-1 h-1.5 rounded-full bg-panel-2" aria-hidden>
        <div className="h-full rounded-full" style={{ width: `${Math.max(2, pct ?? 0)}%`, background: renk }} />
      </div>
      <span className="sr-only">Yüzdelik dilim {Math.round(pct ?? 0)}</span>
    </div>
  );
}
