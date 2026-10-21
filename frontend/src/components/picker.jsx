import { useQuery } from "@tanstack/react-query";
import { Search } from "lucide-react";
import { useState } from "react";

import { api } from "../api/client";
import { useDebounced } from "../lib/useDebounced";

// İsimle arayıp seçtiren kutu. ara: (metin, {signal}) → [{id, name, detail}]
function AramaKutusu({ anahtar, ara, onSelect, placeholder, label, exclude = [] }) {
  const [metin, setMetin] = useState("");
  const aranan = useDebounced(metin.trim(), 300);
  const oneriler = useQuery({
    queryKey: [...anahtar, aranan],
    queryFn: ({ signal }) => ara(aranan, { signal }),
    enabled: aranan.length >= 2,
  });
  const liste = (oneriler.data ?? []).filter((o) => !exclude.includes(o.id));

  return (
    <div className="relative">
      <Search className="pointer-events-none absolute left-2.5 top-1/2 size-4 -translate-y-1/2 text-muted" aria-hidden />
      <input
        type="search"
        value={metin}
        onChange={(e) => setMetin(e.target.value)}
        placeholder={placeholder}
        aria-label={label}
        className="h-9 w-full rounded-sm border border-line bg-panel pl-8 pr-3 text-sm focus:border-accent focus:outline-none"
      />
      {aranan.length >= 2 && liste.length > 0 && (
        <ul className="absolute z-10 mt-1 w-full overflow-hidden rounded-sm border border-line bg-panel shadow-lg">
          {liste.map((o) => (
            <li key={o.id}>
              <button type="button" onClick={() => { onSelect(o.id, o); setMetin(""); }}
                      className="flex w-full justify-between gap-2 px-3 py-2 text-left text-sm hover:bg-panel-2">
                <span className="truncate">{o.name}</span>
                <span className="shrink-0 text-xs text-muted">{o.detail}</span>
              </button>
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}

const oyuncuAra = async (q, opts) =>
  (await api.searchPlayers({ q, limit: 6 }, opts)).players.map((o) => ({ id: o.id, name: o.name, detail: o.club }));

const kulupAra = async (q, opts) =>
  (await api.searchClubs(q, opts)).clubs.map((k) => ({ ...k, detail: k.competition }));

// Keşif: "buna benzeyen", Karşılaştırma: "oyuncu ekle"
export function PlayerPicker(props) {
  return <AramaKutusu anahtar={["players", "picker"]} ara={oyuncuAra} {...props} />;
}

// Rakip analizi: rakip ve kendi takımın
export function ClubPicker(props) {
  return <AramaKutusu anahtar={["clubs", "search"]} ara={kulupAra} {...props} />;
}
