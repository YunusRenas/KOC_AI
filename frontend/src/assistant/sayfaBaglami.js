import { useQueryClient } from "@tanstack/react-query";
import { useMemo, useState, useSyncExternalStore } from "react";
import { useLocation } from "react-router";

// Bulunduğun sayfanın asistana etiketi: {type, id | ids, label}. Adlar sayfanın zaten yüklediği
// React Query verisinden okunur (ek istek yok); veri gelince etiket kendiliğinden görünür.
function hesapla(qc, pathname, search) {
  const oyuncu = pathname.match(/^\/oyuncular\/(\d+)/);
  if (oyuncu) {
    const ad = qc.getQueryData(["player", oyuncu[1]])?.player?.name;
    return ad ? { type: "player", id: Number(oyuncu[1]), label: ad } : null;
  }

  const params = new URLSearchParams(search);

  if (pathname === "/rakip" && params.get("rakip")) {
    const id = Number(params.get("rakip"));
    const veri = qc.getQueriesData({ queryKey: ["opponent", id] }).map(([, d]) => d).find((d) => d?.club?.name);
    return veri ? { type: "club", id, label: veri.club.name } : null;
  }

  if (pathname === "/karsilastir") {
    const ids = (params.get("ids") ?? "").split(",").map(Number).filter((x) => Number.isInteger(x) && x > 0);
    if (ids.length !== 2) return null;
    const adlar = ids.map((id) => qc.getQueryData(["player", String(id)])?.player?.name);
    return adlar.every(Boolean) ? { type: "players", ids, label: adlar.join(" – ") } : null;
  }

  return null;
}

export function useSayfaBaglami() {
  const { pathname, search } = useLocation();
  const qc = useQueryClient();
  const adres = pathname + search;

  // Önbellek her değiştiğinde etiket yeniden hesaplanır; metin aynıysa yeniden çizim olmaz
  const metin = useSyncExternalStore(
    (bildir) => qc.getQueryCache().subscribe(bildir),
    () => JSON.stringify(hesapla(qc, pathname, search)),
  );
  const sayfa = useMemo(() => JSON.parse(metin), [metin]);

  // ✕ yalnız bu adres için: başka sayfaya geçince kapatma unutulur
  const [kapatilan, setKapatilan] = useState(null);
  const [sonAdres, setSonAdres] = useState(adres);
  if (sonAdres !== adres) {
    setSonAdres(adres);
    setKapatilan(null);
  }

  return { sayfa: kapatilan === adres ? null : sayfa, kapat: () => setKapatilan(adres) };
}
