import { keepPreviousData, useQuery } from "@tanstack/react-query";
import clsx from "clsx";
import { Search, X } from "lucide-react";
import { useEffect, useMemo, useState } from "react";
import { Link, useNavigate, useSearchParams } from "react-router";

import { api } from "../api/client";
import { DataLevel, Empty, ErrorBox, Loading } from "../components/ui";
import { BOLGE, euro, POZISYON, pozisyonAdi, tarih } from "../lib/format";
import { useDebounced } from "../lib/useDebounced";

const SAYFA = 25;
const BUTCELER = [500_000, 1_000_000, 2_000_000, 5_000_000, 10_000_000, 25_000_000];
const FILTRELER = ["position", "competition", "age_min", "age_max", "max_value"];

function Secim({ label, value, onChange, children }) {
  return (
    <label className="flex min-w-0 flex-col gap-1 text-xs text-muted">
      {label}
      <select
        value={value}
        onChange={(e) => onChange(e.target.value)}
        className="h-9 min-w-0 rounded-sm border border-line bg-panel px-2 text-sm text-text hover:border-line-strong"
      >
        {children}
      </select>
    </label>
  );
}

function YasAraligi({ min, max, onChange }) {
  const yaslar = Array.from({ length: 27 }, (_, i) => 16 + i);

  return (
    <fieldset className="flex min-w-0 flex-col gap-1 text-xs text-muted">
      <legend className="mb-1">Yaş</legend>
      <div className="flex items-center gap-1">
        <select
          aria-label="En küçük yaş"
          value={min}
          onChange={(e) => onChange("age_min", e.target.value)}
          className="h-9 rounded-sm border border-line bg-panel px-2 text-sm text-text"
        >
          <option value="">en az</option>
          {yaslar.map((y) => <option key={y} value={y}>{y}</option>)}
        </select>
        <span aria-hidden>–</span>
        <select
          aria-label="En büyük yaş"
          value={max}
          onChange={(e) => onChange("age_max", e.target.value)}
          className="h-9 rounded-sm border border-line bg-panel px-2 text-sm text-text"
        >
          <option value="">en çok</option>
          {yaslar.map((y) => <option key={y} value={y}>{y}</option>)}
        </select>
      </div>
    </fieldset>
  );
}

export default function SearchPage() {
  const [params, setParams] = useSearchParams();
  const navigate = useNavigate();
  const [metin, setMetin] = useState(params.get("q") ?? "");
  const aranan = useDebounced(metin.trim(), 300);
  const offset = Number(params.get("offset") ?? 0);

  // Arama kutusu değişince adres çubuğunu güncelle (sayfa başa döner)
  useEffect(() => {
    const mevcut = params.get("q") ?? "";
    if (aranan === mevcut) return;

    const yeni = new URLSearchParams(params);
    aranan.length >= 2 ? yeni.set("q", aranan) : yeni.delete("q");
    yeni.delete("offset");
    setParams(yeni, { replace: true });
  }, [aranan]); // eslint-disable-line react-hooks/exhaustive-deps

  function filtre(anahtar, deger) {
    const yeni = new URLSearchParams(params);
    deger ? yeni.set(anahtar, deger) : yeni.delete(anahtar);
    yeni.delete("offset");
    setParams(yeni);
  }

  function sayfaya(yeniOffset) {
    const yeni = new URLSearchParams(params);
    yeniOffset > 0 ? yeni.set("offset", String(yeniOffset)) : yeni.delete("offset");
    setParams(yeni);
  }

  function temizle() {
    setMetin("");
    setParams({});
  }

  const sorgu = useMemo(() => {
    const s = { limit: SAYFA, offset };
    const q = params.get("q");
    if (q && q.length >= 2) s.q = q;
    for (const f of FILTRELER) if (params.get(f)) s[f] = params.get(f);
    return s;
  }, [params, offset]);

  const ligler = useQuery({ queryKey: ["competitions"], queryFn: ({ signal }) => api.competitions({ signal }) });
  const sonuc = useQuery({
    queryKey: ["players", "search", sorgu],
    queryFn: ({ signal }) => api.searchPlayers(sorgu, { signal }),
    placeholderData: keepPreviousData,
  });

  const ligListesi = ligler.data?.competitions ?? [];
  const toplamAktif = ligListesi.reduce((t, l) => t + (l.active_players || 0), 0);
  const gruplar = Object.entries(BOLGE).map(([bolge, ad]) => [ad, ligListesi.filter((l) => l.region === bolge)]);
  const filtreVar = FILTRELER.some((f) => params.get(f)) || params.get("q");
  const oyuncular = sonuc.data?.players ?? [];
  const toplam = sonuc.data?.total ?? 0;

  return (
    <div className="mx-auto max-w-6xl">
      <header className="mb-6">
        <h1 className="font-display text-4xl font-bold tracking-wide sm:text-5xl">Oyuncu ara</h1>
        <p className="mt-1 text-muted">
          {ligler.isSuccess
            ? `${toplamAktif.toLocaleString("tr-TR")} aktif oyuncu, ${ligListesi.filter((l) => l.active_players).length} lig`
            : "Ligler yükleniyor…"}
        </p>
      </header>

      <div role="search" className="mb-4">
        <label htmlFor="arama" className="sr-only">Oyuncu adı</label>
        <div className="relative">
          <Search className="pointer-events-none absolute left-3 top-1/2 size-5 -translate-y-1/2 text-muted" aria-hidden />
          <input
            id="arama"
            type="search"
            value={metin}
            onChange={(e) => setMetin(e.target.value)}
            placeholder="İsim yaz: aksan gerekmez, “djordjevic” de olur"
            autoComplete="off"
            className="h-12 w-full rounded-sm border border-line-strong bg-panel pl-11 pr-4 text-lg placeholder:text-muted/70 focus:border-accent focus:outline-none"
          />
        </div>
      </div>

      <div className="mb-6 grid grid-cols-2 gap-3 sm:grid-cols-[repeat(4,minmax(0,1fr))_auto] sm:items-end">
        <Secim label="Pozisyon" value={params.get("position") ?? ""} onChange={(v) => filtre("position", v)}>
          <option value="">Hepsi</option>
          {Object.entries(POZISYON).map(([k, ad]) => <option key={k} value={k}>{ad}</option>)}
        </Secim>

        <Secim label="Lig" value={params.get("competition") ?? ""} onChange={(v) => filtre("competition", v)}>
          <option value="">Hepsi</option>
          {gruplar.map(([ad, liste]) => liste.length > 0 && (
            <optgroup key={ad} label={ad}>
              {liste.map((l) => (
                <option key={l.key} value={l.key} disabled={!l.active_players}>
                  {l.name} ({l.country}){l.active_players ? "" : ", veri bekleniyor"}
                </option>
              ))}
            </optgroup>
          ))}
        </Secim>

        <YasAraligi min={params.get("age_min") ?? ""} max={params.get("age_max") ?? ""} onChange={filtre} />

        <Secim label="Bütçe (en fazla değer)" value={params.get("max_value") ?? ""} onChange={(v) => filtre("max_value", v)}>
          <option value="">Sınır yok</option>
          {BUTCELER.map((b) => <option key={b} value={b}>{euro(b)}</option>)}
        </Secim>

        {filtreVar && (
          <button
            type="button"
            onClick={temizle}
            className="col-span-2 inline-flex h-9 items-center justify-center gap-1.5 rounded-sm px-3 text-sm text-muted hover:bg-panel-2 hover:text-text sm:col-span-1"
          >
            <X className="size-4" aria-hidden /> Temizle
          </button>
        )}
      </div>

      {sonuc.isError && <ErrorBox error={sonuc.error} onRetry={() => sonuc.refetch()} />}
      {sonuc.isPending && <Loading rows={8} />}

      {sonuc.isSuccess && oyuncular.length === 0 && (
        <Empty>
          Bu filtrelerle aktif oyuncu bulunamadı. Yaş aralığını genişletmeyi ya da lig filtresini kaldırmayı dene.
        </Empty>
      )}

      {oyuncular.length > 0 && (
        <>
          <p className="mb-2 text-sm text-muted" aria-live="polite">
            {toplam.toLocaleString("tr-TR")} oyuncu{params.get("q") ? ", benzerliğe göre sıralı" : ", değere göre sıralı"}
          </p>

          <div className={clsx("overflow-x-auto transition-opacity", sonuc.isPlaceholderData && "opacity-60")}>
            <table className="w-full border-collapse text-left text-[15px]">
              <thead>
                <tr className="border-b border-line-strong text-xs text-muted">
                  <th scope="col" className="py-2 pr-3 font-medium">Oyuncu</th>
                  <th scope="col" className="hidden py-2 pr-3 font-medium md:table-cell">Kulüp</th>
                  <th scope="col" className="py-2 pr-3 text-right font-medium">Yaş</th>
                  <th scope="col" className="hidden py-2 pr-3 font-medium sm:table-cell">Pozisyon</th>
                  <th scope="col" className="py-2 pr-3 text-right font-medium">Değer</th>
                  <th scope="col" className="hidden py-2 font-medium lg:table-cell">Sözleşme</th>
                </tr>
              </thead>
              <tbody>
                {oyuncular.map((o) => (
                  <tr
                    key={o.id}
                    onClick={() => navigate(`/oyuncular/${o.id}`)}
                    className="cursor-pointer border-b border-line hover:bg-panel"
                  >
                    <td className="py-2.5 pr-3">
                      <Link to={`/oyuncular/${o.id}`} className="font-medium hover:text-accent" onClick={(e) => e.stopPropagation()}>
                        {o.name}
                      </Link>
                      <div className="text-xs text-muted">
                        <span className="md:hidden">{o.club ?? "Kulüp yok"}, </span>
                        {o.nationality ?? "—"}
                      </div>
                    </td>
                    <td className="hidden py-2.5 pr-3 md:table-cell">
                      <div className="flex items-center gap-2">
                        <DataLevel level={o.data_level} />
                        <div>
                          <div>{o.club ?? "—"}</div>
                          <div className="text-xs text-muted">{o.competition ?? ""}</div>
                        </div>
                      </div>
                    </td>
                    <td className="num py-2.5 pr-3 text-right text-base">{o.age ?? "—"}</td>
                    <td className="hidden py-2.5 pr-3 sm:table-cell">{pozisyonAdi(o)}</td>
                    <td className="num py-2.5 pr-3 text-right text-base">{euro(o.market_value_eur)}</td>
                    <td className="hidden py-2.5 text-sm text-muted lg:table-cell">{tarih(o.contract_until)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>

          {toplam > SAYFA && (
            <nav aria-label="Sayfalar" className="mt-4 flex items-center justify-between text-sm">
              <button
                type="button"
                disabled={offset === 0}
                onClick={() => sayfaya(Math.max(0, offset - SAYFA))}
                className="rounded-sm border border-line px-3 py-1.5 disabled:opacity-40"
              >
                Önceki
              </button>
              <span className="num text-muted">
                {offset + 1}–{Math.min(offset + SAYFA, toplam)} / {toplam.toLocaleString("tr-TR")}
              </span>
              <button
                type="button"
                disabled={offset + SAYFA >= toplam}
                onClick={() => sayfaya(offset + SAYFA)}
                className="rounded-sm border border-line px-3 py-1.5 disabled:opacity-40"
              >
                Sonraki
              </button>
            </nav>
          )}
        </>
      )}
    </div>
  );
}
