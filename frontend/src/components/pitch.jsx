import { useId } from "react";
import { useTranslation } from "react-i18next";

import { useDomain } from "../i18n";
import { hucre, nokta } from "../lib/oyunStili";

// Saha çizimleri. Ölçüler metre: 68 × 105. Dikey saha, hücum yönü yukarı.

const CIZGI = { fill: "none", stroke: "var(--chalk)", strokeWidth: 0.35 };

function SahaCizgileri({ yari = false }) {
  const boy = yari ? 52.5 : 105;

  return (
    <g {...CIZGI}>
      <rect x="0" y="0" width="68" height={boy} />
      {/* Üst (rakip) ceza sahası, altıpas, penaltı noktası ve yay */}
      <rect x={68 / 2 - 20.16} y="0" width="40.32" height="16.5" />
      <rect x={68 / 2 - 9.16} y="0" width="18.32" height="5.5" />
      <circle cx="34" cy="11" r="0.35" fill="var(--chalk)" />
      <path d="M 26.7 16.5 A 9.15 9.15 0 0 0 41.3 16.5" />
      <line x1="30.34" y1="0" x2="37.66" y2="0" stroke="var(--muted)" strokeWidth="0.9" />
      {/* Orta saha */}
      {yari ? (
        <path d="M 24.85 52.5 A 9.15 9.15 0 0 1 43.15 52.5" />
      ) : (
        <>
          <line x1="0" y1="52.5" x2="68" y2="52.5" />
          <circle cx="34" cy="52.5" r="9.15" />
          <rect x={68 / 2 - 20.16} y={105 - 16.5} width="40.32" height="16.5" />
          <rect x={68 / 2 - 9.16} y={105 - 5.5} width="18.32" height="5.5" />
          <path d="M 26.7 88.5 A 9.15 9.15 0 0 1 41.3 88.5" />
        </>
      )}
    </g>
  );
}

// Oyuncunun oynadığı pozisyonlar. FotMob pitch_x: soldan sağa 0-1, pitch_y: rakip kaleden 0-1.
export function PositionPitch({ positions, className }) {
  const { t } = useTranslation();
  const d = useDomain();
  const kisaAd = (p) => d.pitchPosition[p.position] ?? p.label;
  const enCok = Math.max(1, ...positions.map((p) => p.matches || 0));
  const liste = positions.map((p) => t("charts.positionMatches", { name: kisaAd(p), count: p.matches ?? "?" })).join(", ");

  return (
    <svg viewBox="-2 -2 72 109" className={className} role="img"
         aria-label={t("charts.positionsAria", { list: liste })}>
      <rect x="-2" y="-2" width="72" height="109" fill="var(--turf)" rx="1" />
      <SahaCizgileri />
      {positions.filter((p) => p.pitch_x != null && p.pitch_y != null).map((p) => {
        const r = 3 + 4 * Math.sqrt((p.matches || 0) / enCok);
        const x = p.pitch_x * 68;
        const y = p.pitch_y * 105;

        return (
          <g key={p.position}>
            <circle cx={x} cy={y} r={r}
                    fill={p.is_main ? "var(--accent)" : "transparent"}
                    stroke="var(--accent)" strokeWidth={p.is_main ? 0 : 0.7} opacity={p.is_main ? 1 : 0.85} />
            <text x={x} y={y + r + 5} textAnchor="middle" fontSize="4.6" fill="var(--muted)"
                  style={{ fontFamily: "var(--font-display)" }}>
              {kisaAd(p)}
            </text>
          </g>
        );
      })}
    </svg>
  );
}

// Şut haritası: yarım saha. FotMob şut x: 0-105 (rakip kale 105'te), y: 0-68.
export function ShotMap({ shots, className }) {
  const { t } = useTranslation();
  const d = useDomain();
  const goller = shots.filter((s) => s.result === "Goal").length;
  const toplamXg = shots.reduce((t, s) => t + (s.xg || 0), 0);

  return (
    <svg viewBox="-2 -2 72 56.5" className={className} role="img"
         aria-label={t("charts.shotsAria", { shots: shots.length, goals: goller, xg: toplamXg.toFixed(2) })}>
      <rect x="-2" y="-2" width="72" height="56.5" fill="var(--turf)" rx="1" />
      <SahaCizgileri yari />
      {shots.filter((s) => s.x != null && s.y != null && s.x >= 52.5).map((s, i) => {
        const gol = s.result === "Goal";
        const r = 0.9 + 3.2 * Math.sqrt(s.xg || 0.01);

        return (
          <circle key={s.shot_id ?? i} cx={68 - s.y} cy={105 - s.x} r={r}
                  fill={gol ? "var(--accent)" : "transparent"}
                  stroke={gol ? "var(--accent)" : "var(--text)"} strokeWidth="0.45" opacity={gol ? 0.95 : 0.6}>
            <title>{`${s.minute}' ${d.shotResult[s.result] ?? s.result}, xG ${(s.xg ?? 0).toFixed(2)}`}</title>
          </circle>
        );
      })}
    </svg>
  );
}

function soyad(ad) {
  const parcalar = (ad ?? "").trim().split(/\s+/);
  return parcalar.length > 1 ? parcalar.slice(1).join(" ") : parcalar[0];
}

// Muhtemel ilk 11. FotMob yerleşimi: x 0 (kendi kalesi) → 1 (rakip kale), y 0 sol → 1 sağ.
// Dikey sahada hücum yönü yukarı. Dolu daire: o konumda düzenli oynayan; boş daire: belirsiz.
// p.title verilirse ipucu metni o olur (diziliş önerisinde yuva + uyum).
export function LineupPitch({ players, className }) {
  const { t } = useTranslation();
  const liste = players.map((p) => p.name).join(", ");

  return (
    <svg viewBox="-2 -2 72 109" className={className} role="img" aria-label={t("opponent.xiAria", { list: liste })}>
      <rect x="-2" y="-2" width="72" height="109" fill="var(--turf)" rx="1" />
      <SahaCizgileri />
      {players.map((p) => {
        const cx = 4 + p.y * 60;
        const cy = 105 - p.x * 105;
        const kesin = p.confidence >= 0.5;

        return (
          <g key={p.player_ref}>
            <title>{p.title ?? `${p.name}: ${t("opponent.xiConfidence", { pct: Math.round(p.confidence * 100) })}`}</title>
            <circle cx={cx} cy={cy} r="3.4" fill={kesin ? "var(--accent)" : "var(--turf)"}
                    stroke="var(--accent)" strokeWidth="0.7" strokeDasharray={kesin ? undefined : "1.2 0.9"} />
            <text x={cx} y={cy + 7.6} textAnchor="middle" fontSize="3.9" fill="var(--text)"
                  style={{ fontFamily: "var(--font-display)" }}>
              {soyad(p.name)}
            </text>
          </g>
        );
      })}
    </svg>
  );
}

// Isı haritası: dikey saha, hücum yukarı. grid düz dizi (satır × cols + sütun); opaklık sayı / en büyük sayı.
export function HeatMap({ grid, cols, rows, avg, period, count, className, ariaLabel }) {
  const { t } = useTranslation();
  const filtre = `isi${useId().replace(/[^a-zA-Z0-9_-]/g, "")}`;
  const enCok = Math.max(1, ...grid);
  const ort = avg ? nokta(avg) : null;

  return (
    <svg viewBox="-2 -2 72 109" className={className} role="img" aria-label={ariaLabel ?? t("player.matchProfile.heatAria", { period, count })}>
      <rect x="-2" y="-2" width="72" height="109" fill="var(--turf)" rx="1" />
      <defs>
        <filter id={filtre} x="-5%" y="-5%" width="110%" height="110%">
          <feGaussianBlur stdDeviation="2.2" />
        </filter>
      </defs>
      <g filter={`url(#${filtre})`}>
        {grid.map((sayi, i) => {
          if (!sayi) return null;
          const h = hucre(i, cols, rows);

          return <rect key={i} x={h.x} y={h.y} width={h.w} height={h.h} fill="var(--warn)" opacity={sayi / enCok} />;
        })}
      </g>
      <SahaCizgileri />
      {ort && <circle cx={ort.cx} cy={ort.cy} r="1.8" fill="var(--text)" stroke="var(--turf)" strokeWidth="0.6" />}
    </svg>
  );
}

// Gerçek ortalama diziliş (8.7b): boş daire kâğıttaki yer, dolu daire dokunuş ortalaması, aralarında ince çizgi.
// paper/real metre (x 0-105 hücum yönü, y 0-68 sol → sağ); real null ise yalnız boş daire çizilir.
export function AverageShapePitch({ players, className }) {
  const { t } = useTranslation();
  const liste = players.map((p) => p.name).join(", ");

  return (
    <svg viewBox="-2 -2 72 109" className={className} role="img" aria-label={t("opponent.play.shapeAria", { list: liste })}>
      <rect x="-2" y="-2" width="72" height="109" fill="var(--turf)" rx="1" />
      <SahaCizgileri />
      {players.map((p) => {
        const k = nokta(p.paper);
        const g = p.real ? nokta(p.real) : null;
        const ad = g ?? k;

        return (
          <g key={`${p.player_id}-${p.position}`}>
            <title>{p.name}</title>
            {g && <line x1={k.cx} y1={k.cy} x2={g.cx} y2={g.cy} stroke="var(--accent)" strokeWidth="0.4" opacity="0.7" />}
            <circle cx={k.cx} cy={k.cy} r="2.4" fill="none" stroke="var(--accent)" strokeWidth="0.5" strokeDasharray="1 0.8" />
            {g && <circle cx={g.cx} cy={g.cy} r="2.8" fill="var(--accent)" stroke="var(--turf)" strokeWidth="0.5" />}
            <text x={ad.cx} y={ad.cy + 6.6} textAnchor="middle" fontSize="3.6" fill="var(--text)"
                  style={{ fontFamily: "var(--font-display)" }}>
              {soyad(p.name)}
            </text>
          </g>
        );
      })}
    </svg>
  );
}
