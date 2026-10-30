import { useQuery, useQueryClient } from "@tanstack/react-query";
import clsx from "clsx";
import { ArrowLeftRight, Clock, FileText, HeartPulse, TrendingDown, TrendingUp, UserMinus } from "lucide-react";
import { useEffect } from "react";
import { useTranslation } from "react-i18next";
import { Link } from "react-router";

import { api } from "../api/client";
import { Empty, ErrorBox, Loading, Panel } from "../components/ui";
import { useDomain, useFormat } from "../i18n";
import { grupla, olayAnahtari, olayParametreleri } from "../lib/brifing";

const IKON = {
  injury_new: HeartPulse, injury_return: HeartPulse, injury_extended: HeartPulse,
  club_change: ArrowLeftRight, contract_extended: FileText, contract_expiring: FileText, inactive: UserMinus,
  form_up: TrendingUp, form_down: TrendingDown, minutes_lost: Clock,
};
const OLUMSUZ = new Set(["injury_new", "injury_extended", "contract_expiring", "inactive", "form_down", "minutes_lost"]);

function useGoreliGun() {
  const { t } = useTranslation();
  const f = useFormat();
  return (iso) => {
    const gun = Math.round((new Date().setHours(0, 0, 0, 0) - new Date(`${iso}T00:00:00`).getTime()) / 864e5);
    return gun === 0 ? t("briefing.today") : gun === 1 ? t("briefing.yesterday") : f.gunAy(iso);
  };
}

// Olayın ham sayılarını cümle parametrelerine çevirir (tarih, euro, yüzde dile göre)
function useParametreler() {
  const f = useFormat();
  const d = useDomain();
  return (o) => {
    const p = olayParametreleri(o);
    const deger = o.type === "value_change";
    return {
      ...p,
      injury: o.details.injury_raw ? d.injuryName(o.details) : "",
      until: f.tarih(p.until),
      from: deger ? f.euro(p.from) : f.tarih(p.from),
      to: deger ? f.euro(p.to) : f.tarih(p.to),
      fee: f.euro(p.fee),
      pct: f.yuzde(p.pct),
      days: f.sayi(p.days),
      last5: f.ondalik(p.last5, 1),
      season: f.ondalik(p.season, 1),
      minutes: (p.minutes ?? []).join(", "),
    };
  };
}

function OlaySatiri({ o }) {
  const { t } = useTranslation();
  const goreli = useGoreliGun();
  const parametreler = useParametreler();
  const Ikon = o.type === "value_change" ? (o.details.pct > 0 ? TrendingUp : TrendingDown) : IKON[o.type] ?? Clock;
  const olumsuz = OLUMSUZ.has(o.type) || (o.type === "value_change" && o.details.pct < 0);

  return (
    <li className="flex items-start gap-3 border-b border-line py-3 last:border-b-0">
      <Ikon className={clsx("mt-0.5 size-4 shrink-0", olumsuz ? "text-warn" : "text-accent")} aria-hidden />
      <div className="min-w-0 flex-1">
        <Link to={`/oyuncular/${o.player.id}`} className="font-medium hover:text-accent">{o.player.name}</Link>
        <p className="text-sm text-muted">{t(olayAnahtari(o), parametreler(o))}</p>
      </div>
      <span className="shrink-0 text-xs text-muted">{goreli(o.happened_on)}</span>
    </li>
  );
}

function Liste({ baslik, olaylar }) {
  if (!olaylar.length) return null;
  return (
    <div className="mb-3">
      <h3 className="mb-1 text-xs font-semibold text-muted">{baslik}</h3>
      <ul>{olaylar.map((o) => <OlaySatiri key={o.id} o={o} />)}</ul>
    </div>
  );
}

function Bolum({ baslik, olaylar, readUpto, bos }) {
  const { t } = useTranslation();
  const { yeni, onceki } = grupla(olaylar, readUpto);

  return (
    <Panel title={baslik} className="mb-8">
      {bos ?? (olaylar.length === 0
        ? <Empty>{t("briefing.noEvents")}</Empty>
        : (
          <>
            <Liste baslik={t("briefing.new")} olaylar={yeni} />
            <Liste baslik={t("briefing.earlier")} olaylar={onceki} />
          </>
        ))}
    </Panel>
  );
}

function SonGuncelleme({ son }) {
  const { t, i18n } = useTranslation();
  const f = useFormat();

  if (!son) return <p className="mt-1 text-sm text-muted">{t("briefing.neverRefreshed")}</p>;
  const saat = new Date(son.at).toLocaleTimeString(i18n.language, { hour: "2-digit", minute: "2-digit" });
  const tarih = `${f.tarih(son.at)} ${saat}`;
  const uyari = { failed: "briefing.refreshFailed", partial: "briefing.refreshPartial" }[son.status];
  return uyari
    ? <p className="mt-1 text-sm text-warn">{t(uyari, { date: tarih })}</p>
    : <p className="mt-1 text-sm text-muted">{t("briefing.lastRefresh", { date: tarih })}</p>;
}

export default function BriefingPage() {
  const { t } = useTranslation();
  const qc = useQueryClient();
  // Açılıştaki okundu sınırı bu ziyaret boyunca sabit kalsın ("Yeni" etiketleri kaybolmasın):
  // sayfa açıkken yeniden çekilmez, sayfadan çıkınca önbellekten atılır.
  const veri = useQuery({
    queryKey: ["briefing"],
    queryFn: ({ signal }) => api.briefing({ signal }),
    staleTime: Infinity,
    gcTime: 0,
    refetchOnWindowFocus: false,
  });
  const izlenen = useQuery({ queryKey: ["watchlist", "ids"], queryFn: ({ signal }) => api.watchlistIds({ signal }) });

  const b = veri.data;
  useEffect(() => {
    if (!b) return;
    const enBuyuk = Math.max(0, ...b.watchlist.map((o) => o.id), ...b.squad.map((o) => o.id));
    if (enBuyuk > b.read_upto) {
      api.briefingRead(enBuyuk)
        .then(() => qc.invalidateQueries({ queryKey: ["briefing-unread"] }))
        .catch(() => {});
    }
  }, [b, qc]);

  const izlemeBos = (izlenen.data?.ids ?? []).length === 0;

  return (
    <div className="mx-auto max-w-3xl">
      <header className="mb-6">
        <h1 className="font-display text-4xl font-bold tracking-wide sm:text-5xl">{t("briefing.title")}</h1>
        <p className="mt-1 text-muted">{t("briefing.subtitle")}</p>
        {b && <SonGuncelleme son={b.last_refresh} />}
      </header>

      {veri.isPending && <Loading rows={5} />}
      {veri.isError && <ErrorBox error={veri.error} onRetry={() => veri.refetch()} />}
      {b && (
        <>
          <Bolum
            baslik={t("briefing.watchlist")}
            olaylar={b.watchlist}
            readUpto={b.read_upto}
            bos={b.watchlist.length === 0 && izlenen.data && izlemeBos
              ? (
                <Empty>
                  {t("briefing.emptyWatchlist")}{" "}
                  <Link to="/oyuncular" className="text-accent hover:underline">{t("briefing.findPlayers")}</Link>
                </Empty>
              )
              : undefined}
          />
          <Bolum
            baslik={b.my_club ? t("briefing.squad", { club: b.my_club.name }) : t("briefing.squadNoTeam")}
            olaylar={b.squad}
            readUpto={b.read_upto}
            bos={b.my_club ? undefined : (
              <Empty>
                {t("briefing.noTeam")}{" "}
                <Link to="/rakip" className="text-accent hover:underline">{t("briefing.pickTeam")}</Link>
              </Empty>
            )}
          />
        </>
      )}
    </div>
  );
}
