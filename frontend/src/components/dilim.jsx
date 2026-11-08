import clsx from "clsx";

import { useFormat } from "../i18n";

// Karşılaştırma tablosunun ortak parçaları (ComparePage ve KarsilastirMacVerisi)

export function Bolum({ baslik, sutun }) {
  return (
    <tr>
      <th scope="colgroup" colSpan={sutun + 1}
          className="pb-2 pt-6 text-left font-display text-base font-semibold tracking-wide">
        {baslik}
      </th>
    </tr>
  );
}

export function Satir({ etiket, hucreler, enIyi = new Set() }) {
  return (
    <tr className="border-b border-line align-top">
      <th scope="row" className="py-2 pr-4 text-left text-xs font-normal text-muted">{etiket}</th>
      {hucreler.map((h, i) => (
        <td key={i} className={clsx("num py-2 pr-4", enIyi.has(i) && "font-semibold text-accent")}>{h ?? "—"}</td>
      ))}
    </tr>
  );
}

// pct yoksa çubuk çizilmez: değer varsa yalnız değer, o da yoksa "—"
// hazirMetin: çağıranın biçimlediği değer (ör. "10,4 km"); verilirse sayı biçimlemesi atlanır
export function DilimCubugu({ pct, per90, value, birim, enIyi, hazirMetin }) {
  const f = useFormat();
  const gosterilen = birim === "%" ? value : per90 ?? value;

  if (gosterilen == null) return "—";

  const metin = hazirMetin ?? (birim === "%" ? f.yuzde(value) : f.ondalik(gosterilen, 2));

  if (pct == null) return <span className={clsx(enIyi && "text-accent")}>{metin}</span>;

  return (
    <div>
      <div className="flex items-baseline justify-between gap-2">
        <span>{metin}</span>
        <span className={clsx("text-xs", enIyi ? "text-accent" : "text-muted")}>{Math.round(pct)}</span>
      </div>
      <div className="mt-1 h-1 rounded-full bg-panel-2" aria-hidden>
        <div className={clsx("h-full rounded-full", enIyi ? "bg-accent" : "bg-line-strong")} style={{ width: `${pct}%` }} />
      </div>
    </div>
  );
}
