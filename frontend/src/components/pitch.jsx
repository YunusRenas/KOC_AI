// Saha çizimleri. Ölçüler metre: 68 × 105. Dikey saha, hücum yönü yukarı.

// FotMob pozisyon anahtarları → kısa Türkçe ad
const POZISYON_KISA = {
  keeper: "Kaleci", goalkeeper: "Kaleci",
  centerback: "Stoper", leftback: "Sol bek", rightback: "Sağ bek",
  leftwingback: "Sol kanat bek", rightwingback: "Sağ kanat bek",
  defensivemidfielder: "Ön libero", centralmidfielder: "Merkez", centerattackingmidfielder: "On numara",
  leftmidfielder: "Sol orta", rightmidfielder: "Sağ orta",
  leftwinger: "Sol kanat", rightwinger: "Sağ kanat",
  striker: "Santrfor", centerforward: "Santrfor", secondstriker: "İkinci forvet",
};

const kisaAd = (p) => POZISYON_KISA[p.position] ?? p.label;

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
  const enCok = Math.max(1, ...positions.map((p) => p.matches || 0));

  return (
    <svg viewBox="-2 -2 72 109" className={className} role="img"
         aria-label={`Oynadığı pozisyonlar: ${positions.map((p) => `${kisaAd(p)} (${p.matches ?? "?"} maç)`).join(", ")}`}>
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

const SONUC_ADI = { Goal: "Gol", Miss: "Dışarı", AttemptSaved: "Kurtarıldı", Post: "Direk", Blocked: "Engellendi" };

// Şut haritası: yarım saha. FotMob şut x: 0-105 (rakip kale 105'te), y: 0-68.
export function ShotMap({ shots, className }) {
  const goller = shots.filter((s) => s.result === "Goal").length;
  const toplamXg = shots.reduce((t, s) => t + (s.xg || 0), 0);

  return (
    <svg viewBox="-2 -2 72 56.5" className={className} role="img"
         aria-label={`${shots.length} şut, ${goller} gol, toplam xG ${toplamXg.toFixed(2)}`}>
      <rect x="-2" y="-2" width="72" height="56.5" fill="var(--turf)" rx="1" />
      <SahaCizgileri yari />
      {shots.filter((s) => s.x != null && s.y != null && s.x >= 52.5).map((s) => {
        const gol = s.result === "Goal";
        const r = 0.9 + 3.2 * Math.sqrt(s.xg || 0.01);

        return (
          <circle key={s.shot_id} cx={68 - s.y} cy={105 - s.x} r={r}
                  fill={gol ? "var(--accent)" : "transparent"}
                  stroke={gol ? "var(--accent)" : "var(--text)"} strokeWidth="0.45" opacity={gol ? 0.95 : 0.6}>
            <title>{`${s.minute}' ${SONUC_ADI[s.result] ?? s.result}, xG ${(s.xg ?? 0).toFixed(2)}`}</title>
          </circle>
        );
      })}
    </svg>
  );
}
