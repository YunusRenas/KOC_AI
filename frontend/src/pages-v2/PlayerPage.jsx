import { useQuery } from "@tanstack/react-query";
import { ArrowLeft, HeartPulse } from "lucide-react";
import { Link, useNavigate, useParams } from "react-router";

import { api } from "../api/client";
import { PercentileBar, RatingStrip, ValueChart } from "../components/charts";
import { PositionPitch, ShotMap } from "../components/pitch";
import { DataLevel, Empty, ErrorBox, Loading, Panel } from "../components/ui";
import { AYAK, euro, ondalik, pozisyonAdi, tarih, VERI_SEVIYESI } from "../lib/format";
import { FIZIKSEL, ISTATISTIK, POZISYON_ISTATISTIKLERI, yuzde } from "../lib/stats";

function Bilgi({ etiket, children }) {
  return (
    <div>
      <dt className="text-xs text-muted">{etiket}</dt>
      <dd className="num mt-0.5 text-lg">{children ?? "—"}</dd>
    </div>
  );
}

function Baslik({ p }) {
  return (
    <header className="grid gap-6 md:grid-cols-[minmax(0,1fr)_9.5rem]">
      <div className="min-w-0">
        <h1 className="font-display text-4xl font-bold leading-none tracking-wide sm:text-6xl">{p.name}</h1>
        <p className="mt-3 flex flex-wrap items-center gap-2 text-muted">
          <DataLevel level={p.data_level} />
          <span className="text-text">{p.club ?? "Kulüpsüz"}</span>
          {p.competition && <span>{p.competition}, {p.country}</span>}
        </p>

        {p.current_injury && (
          <p className="mt-4 flex items-center gap-2 rounded-sm bg-warn-soft px-3 py-2 text-sm text-warn">
            <HeartPulse className="size-4 shrink-0" aria-hidden />
            Sakat: {p.current_injury.injury_raw}
            {p.current_injury.date_until ? `, dönüş tahmini ${tarih(p.current_injury.date_until)}` : ", dönüş tarihi belli değil"}
          </p>
        )}

        {!p.is_active && (
          <p className="mt-4 rounded-sm bg-panel-2 px-3 py-2 text-sm text-muted">
            Son 45 günde hiçbir güncel kadroda görünmedi; emekli ya da kulüpsüz olabilir.
          </p>
        )}

        <dl className="mt-6 grid grid-cols-3 gap-x-6 gap-y-4 sm:grid-cols-4 xl:grid-cols-7">
          <Bilgi etiket="Yaş">{p.age}</Bilgi>
          <Bilgi etiket="Pozisyon"><span className="font-sans text-base">{pozisyonAdi(p)}</span></Bilgi>
          <Bilgi etiket="Ayak"><span className="font-sans text-base">{AYAK[p.foot] ?? "—"}</span></Bilgi>
          <Bilgi etiket="Boy">{p.height_cm ? `${p.height_cm} cm` : "—"}</Bilgi>
          <Bilgi etiket="Uyruk"><span className="font-sans text-base">{p.nationality ?? "—"}</span></Bilgi>
          <Bilgi etiket="Sözleşme">{p.contract_until ? new Date(p.contract_until).getFullYear() : "—"}</Bilgi>
          <Bilgi etiket="Piyasa değeri"><span className="text-accent">{euro(p.market_value_eur)}</span></Bilgi>
        </dl>
      </div>

      {p.positions.length > 0 ? (
        <figure className="mx-auto w-40 md:w-full">
          <PositionPitch positions={p.positions} className="w-full" />
          <figcaption className="mt-1 text-center text-xs text-muted">Oynadığı pozisyonlar</figcaption>
        </figure>
      ) : (
        <div className="hidden md:block" />
      )}
    </header>
  );
}

function BuSezon({ p }) {
  const s = p.current_season;

  if (!s) {
    return <Empty>Bu sezon için istatistik henüz toplanmadı.</Empty>;
  }

  const stats = s.stats || {};
  const secilen = (POZISYON_ISTATISTIKLERI[p.position] ?? POZISYON_ISTATISTIKLERI.Attack)
    .filter((k) => stats[k]?.pct90 != null || stats[k]?.pct != null);
  const fiziksel = FIZIKSEL.filter((k) => stats[k]?.value != null);
  // FotMob mesafeyi metre verir → km; hız km/saat
  const fizikselDeger = {
    physical_metrics_distance_covered: (s) => `${ondalik((s.per90 ?? s.value) / 1000, 1)} km`,
    physical_metrics_number_of_sprints: (s) => ondalik(s.per90 ?? s.value, 1),
    physical_metrics_topspeed: (s) => `${ondalik(s.value, 1)} km/sa`,
  };

  return (
    <div>
      <dl className="mb-5 grid grid-cols-4 gap-4">
        <Bilgi etiket="Dakika">{s.minutes?.toLocaleString("tr-TR")}</Bilgi>
        <Bilgi etiket="Gol">{stats.goals?.value ?? 0}</Bilgi>
        <Bilgi etiket="Asist">{stats.assists?.value ?? 0}</Bilgi>
        <Bilgi etiket="Reyting">{stats.rating?.value ? ondalik(stats.rating.value, 2) : "—"}</Bilgi>
      </dl>

      {secilen.length > 0 ? (
        <>
          <p className="mb-1 text-xs text-muted">Çubuk: aynı pozisyondaki oyunculara göre yüzdelik dilim (90 dakika başına)</p>
          <div className="grid gap-x-8 sm:grid-cols-2">
            {secilen.map((k) => (
              <PercentileBar key={k} label={ISTATISTIK[k] ?? k} value={stats[k].value}
                             per90={yuzde(k) ? null : stats[k].per90} pct={stats[k].pct90 ?? stats[k].pct}
                             birim={yuzde(k) ? "%" : ""} />
            ))}
          </div>
        </>
      ) : (
        <Empty>{VERI_SEVIYESI[p.data_level] ?? "Bu ligde ayrıntılı istatistik yok"}. Değerlendirme gol, asist ve dakikaya dayanıyor.</Empty>
      )}

      {fiziksel.length > 0 && (
        <dl className="mt-5 grid grid-cols-3 gap-4 border-t border-line pt-4">
          {fiziksel.map((k) => (
            <Bilgi key={k} etiket={k === "physical_metrics_topspeed" ? ISTATISTIK[k] : `${ISTATISTIK[k]} (90 dk)`}>
              {fizikselDeger[k](stats[k])}
            </Bilgi>
          ))}
        </dl>
      )}
    </div>
  );
}

function Sakatliklar({ injuries, level }) {
  if (!injuries.length) {
    return (
      <Empty>
        Kayıtlı sakatlık yok.
        {level === "C" || level === "B" ? " Bu ligde sakatlıklar eksik kaydedilebiliyor; kayıt olmaması sakatlanmadığı anlamına gelmeyebilir." : ""}
      </Empty>
    );
  }

  const ucYil = new Date();
  ucYil.setFullYear(ucYil.getFullYear() - 3);
  const son = injuries.filter((i) => i.date_from && new Date(i.date_from) >= ucYil);
  const gun = son.reduce((t, i) => t + (i.days_out || 0), 0);
  const mac = son.reduce((t, i) => t + (i.games_missed || 0), 0);

  return (
    <div>
      <p className="mb-3 text-sm text-muted">
        Son 3 yılda <span className="num text-base text-text">{son.length}</span> sakatlık,{" "}
        <span className="num text-base text-text">{gun}</span> gün,{" "}
        <span className="num text-base text-text">{mac}</span> maç kaçırdı
      </p>
      <ol className="space-y-0">
        {injuries.slice(0, 12).map((i, n) => (
          <li key={n} className="grid grid-cols-[5.5rem_minmax(0,1fr)_auto] gap-3 border-b border-line py-2 text-sm">
            <span className="text-muted">{tarih(i.date_from)}</span>
            <span className="truncate">{i.injury_raw}</span>
            <span className="num text-right">
              {i.days_out ?? "?"} gün
              {i.games_missed ? <span className="text-muted">, {i.games_missed} maç</span> : null}
            </span>
          </li>
        ))}
      </ol>
      {injuries.length > 12 && <p className="mt-2 text-xs text-muted">+{injuries.length - 12} eski kayıt</p>}
    </div>
  );
}

function Sezonlar({ seasons }) {
  if (!seasons.length) return <Empty>Sezon geçmişi yok.</Empty>;

  return (
    <div className="overflow-x-auto">
      <table className="w-full text-left text-sm">
        <thead>
          <tr className="border-b border-line-strong text-xs text-muted">
            <th scope="col" className="py-2 pr-3 font-medium">Sezon</th>
            <th scope="col" className="py-2 pr-3 font-medium">Turnuva</th>
            <th scope="col" className="py-2 pr-3 text-right font-medium">Dakika</th>
            <th scope="col" className="py-2 pr-3 text-right font-medium">Gol</th>
            <th scope="col" className="py-2 pr-3 text-right font-medium">Asist</th>
            <th scope="col" className="py-2 text-right font-medium">G+A /90</th>
          </tr>
        </thead>
        <tbody>
          {seasons.slice(0, 20).map((s, n) => {
            const g = s.stats?.goals?.value ?? 0;
            const a = s.stats?.assists?.value ?? 0;
            const ga90 = s.minutes ? ((g + a) * 90) / s.minutes : null;

            return (
              <tr key={n} className="border-b border-line">
                <td className="num py-2 pr-3">{s.season}</td>
                <td className="py-2 pr-3">
                  {s.league ?? s.league_ref.replace(/^(tm|fotmob):/, "")}
                  {s.source === "fotmob" && <span className="ml-2 text-xs text-accent">güncel</span>}
                </td>
                <td className="num py-2 pr-3 text-right">{s.minutes?.toLocaleString("tr-TR") ?? "—"}</td>
                <td className="num py-2 pr-3 text-right">{g}</td>
                <td className="num py-2 pr-3 text-right">{a}</td>
                <td className="num py-2 text-right">{ga90 != null ? ondalik(ga90, 2) : "—"}</td>
              </tr>
            );
          })}
        </tbody>
      </table>
    </div>
  );
}

function Transferler({ transfers }) {
  if (!transfers.length) return <Empty>Transfer kaydı yok.</Empty>;

  return (
    <ol>
      {transfers.slice(0, 8).map((t, n) => (
        <li key={n} className="grid grid-cols-[5.5rem_minmax(0,1fr)_auto] gap-3 border-b border-line py-2 text-sm">
          <span className="text-muted">{tarih(t.date)}</span>
          <span className="truncate">{t.from_club_name} → {t.to_club_name}</span>
          <span className="num text-right">
            {t.fee_eur ? euro(t.fee_eur) : t.fee_eur === 0 ? <span className="text-muted">bedelsiz</span> : <span className="text-muted">—</span>}
          </span>
        </li>
      ))}
    </ol>
  );
}

export default function PlayerPage() {
  const { id } = useParams();
  const navigate = useNavigate();

  const oyuncu = useQuery({ queryKey: ["player", id], queryFn: ({ signal }) => api.player(id, { signal }) });
  const gecmis = useQuery({ queryKey: ["player", id, "history"], queryFn: ({ signal }) => api.playerHistory(id, { signal }) });
  const maclar = useQuery({ queryKey: ["player", id, "matches"], queryFn: ({ signal }) => api.playerMatches(id, { signal }) });
  const sutlar = useQuery({ queryKey: ["player", id, "shots"], queryFn: ({ signal }) => api.playerShots(id, { signal }) });

  const geri = (
    <button type="button" onClick={() => (window.history.length > 1 ? navigate(-1) : navigate("/oyuncular"))}
            className="mb-5 inline-flex items-center gap-1.5 text-sm text-muted hover:text-text">
      <ArrowLeft className="size-4" aria-hidden /> Aramaya dön
    </button>
  );

  if (oyuncu.isPending) return <div className="mx-auto max-w-6xl">{geri}<Loading rows={6} /></div>;

  if (oyuncu.isError) {
    return (
      <div className="mx-auto max-w-6xl">
        {geri}
        {oyuncu.error.status === 404 ? (
          <Empty>Bu oyuncu bulunamadı. <Link to="/oyuncular" className="text-accent underline">Yeniden ara</Link></Empty>
        ) : (
          <ErrorBox error={oyuncu.error} onRetry={() => oyuncu.refetch()} />
        )}
      </div>
    );
  }

  const p = oyuncu.data.player;
  const sutListesi = sutlar.data?.shots ?? [];
  const xg = sutListesi.reduce((t, s) => t + (s.xg || 0), 0);

  return (
    <div className="mx-auto max-w-6xl">
      {geri}
      <Baslik p={p} />

      <div className="mt-10 grid gap-10 lg:grid-cols-[minmax(0,1.6fr)_minmax(0,1fr)]">
        <div className="space-y-10">
          <Panel title={p.current_season ? `Bu sezon (${p.current_season.season})` : "Bu sezon"}>
            <BuSezon p={p} />
          </Panel>

          <Panel title="Son maçlar">
            {maclar.isPending && <Loading rows={2} />}
            {maclar.isError && <ErrorBox error={maclar.error} onRetry={() => maclar.refetch()} />}
            {maclar.data && (maclar.data.matches.length
              ? <RatingStrip matches={maclar.data.matches} />
              : <Empty>Maç kaydı henüz toplanmadı.</Empty>)}
          </Panel>

          <Panel title="Piyasa değeri">
            {gecmis.isPending && <Loading rows={3} />}
            {gecmis.isError && <ErrorBox error={gecmis.error} onRetry={() => gecmis.refetch()} />}
            {gecmis.data && (gecmis.data.market_values.length > 1
              ? <ValueChart values={gecmis.data.market_values} />
              : <Empty>Değer geçmişi yok. Bu oyuncu Kaggle veri setinin kapsamadığı bir ligden geliyor olabilir.</Empty>)}
          </Panel>

          <Panel title="Sezonlar">
            {gecmis.data && <Sezonlar seasons={gecmis.data.seasons} />}
          </Panel>
        </div>

        <div className="space-y-10">
          <Panel title="Şut haritası"
                 action={sutListesi.length > 0 && (
                   <span className="num text-sm text-muted">
                     {sutListesi.length} şut, {sutListesi.filter((s) => s.result === "Goal").length} gol, xG {ondalik(xg, 2)}
                   </span>
                 )}>
            {sutlar.isPending && <Loading rows={3} />}
            {sutlar.data && (sutListesi.length
              ? (
                <figure>
                  <ShotMap shots={sutListesi} className="w-full" />
                  <figcaption className="mt-2 text-xs text-muted">Daire büyüklüğü şutun gol olma ihtimali (xG); dolu daire gol.</figcaption>
                </figure>
              )
              : <Empty>{p.data_level === "A" ? "Bu sezon şut kaydı yok." : "Bu ligde şut konumu verisi yok."}</Empty>)}
          </Panel>

          <Panel title="Sakatlık geçmişi">
            {gecmis.isPending && <Loading rows={3} />}
            {gecmis.data && <Sakatliklar injuries={gecmis.data.injuries} level={p.data_level} />}
          </Panel>

          <Panel title="Transferler">
            {gecmis.data && <Transferler transfers={gecmis.data.transfers} />}
          </Panel>
        </div>
      </div>
    </div>
  );
}
