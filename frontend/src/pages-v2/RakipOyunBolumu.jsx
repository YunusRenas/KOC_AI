// Rakip oyun yapısı (8.7b): gerçek ortalama diziliş, oynadıkları bölgeler, kilit pasörler, zayıf halkalar.
// Dört panel aynı sorgunun sonucunu (q = useQuery(api.opponentPlay)) alır; her biri kendi bekleme/hata durumunu çizer.
import { useTranslation } from "react-i18next";
import { Link } from "react-router";

import { AverageShapePitch, HeatMap } from "../components/pitch";
import { Empty, ErrorBox, Loading } from "../components/ui";
import { useFormat } from "../i18n";

function Durum({ q, children }) {
  if (q.isPending) return <Loading rows={4} />;
  if (q.isError) return <ErrorBox error={q.error} onRetry={() => q.refetch()} />;
  return children(q.data);
}

function Kapsam({ yapilan, istenen }) {
  const { t } = useTranslation();
  if (yapilan >= istenen) return null;
  return <p className="mb-2 text-xs text-muted">{t("opponent.play.basedOn", { requested: istenen, done: yapilan })}</p>;
}

function OyuncuAdi({ o }) {
  return o.player_id ? <Link to={`/oyuncular/${o.player_id}`} className="hover:text-accent">{o.name}</Link> : o.name;
}

export function OrtalamaDizilis({ q }) {
  const { t } = useTranslation();

  return (
    <Durum q={q}>
      {(v) => {
        if (!v.coverage.touches) return <Empty>{t("opponent.play.noTouches")}</Empty>;
        if (!v.average_shape) return <Empty>{t("opponent.play.noXi")}</Empty>;

        return (
          <figure>
            <Kapsam yapilan={v.based_on.touches} istenen={v.based_on.requested} />
            <AverageShapePitch players={v.average_shape.players} className="mx-auto w-full max-w-xs" />
            <figcaption className="mt-1 text-xs text-muted">
              {t("opponent.play.touchNote")} · ◌ {t("opponent.play.legendPaper")} · ● {t("opponent.play.legendReal")}
            </figcaption>
            {v.average_shape.notes.length > 0 && (
              <ul className="mt-3 space-y-1 text-sm">
                {v.average_shape.notes.map((n) => (
                  <li key={`${n.player_id}-${n.kind}`}>{t(`opponent.play.note.${n.kind}`, { name: n.name, meters: n.meters })}</li>
                ))}
              </ul>
            )}
          </figure>
        );
      }}
    </Durum>
  );
}

const TONLAR = ["opacity-100", "opacity-60", "opacity-30"];

function YuzdeCubugu({ etiket, parcalar }) {
  const f = useFormat();

  return (
    <div>
      <p className="mb-1 text-xs text-muted">{etiket}</p>
      <div className="flex h-3 overflow-hidden rounded-sm bg-panel" aria-hidden>
        {parcalar.map((p, i) => (
          <div key={p.anahtar} className={`bg-accent ${TONLAR[i]}`} style={{ width: `${p.deger}%` }} />
        ))}
      </div>
      <p className="num mt-1 text-sm">{parcalar.map((p) => `${p.ad} ${f.yuzde(p.deger)}`).join(" · ")}</p>
    </div>
  );
}

export function Bolgeler({ q }) {
  const { t } = useTranslation();

  return (
    <Durum q={q}>
      {(v) => {
        if (!v.coverage.touches || !v.zones) return <Empty>{t("opponent.play.noTouches")}</Empty>;
        const z = v.zones;
        const parca = (grup, anahtarlar) => anahtarlar.map((k) => ({ anahtar: k, ad: t(`opponent.play.${grup}.${k}`), deger: z[grup][k] }));

        return (
          <div>
            <Kapsam yapilan={v.based_on.touches} istenen={v.based_on.requested} />
            <HeatMap grid={z.grid} cols={z.cols} rows={z.rows} className="mx-auto w-full max-w-xs"
                     ariaLabel={t("opponent.play.zonesAria", z.lanes)} />
            <div className="mt-4 space-y-3">
              <YuzdeCubugu etiket={t("opponent.play.lanesLabel")} parcalar={parca("lanes", ["left", "center", "right"])} />
              <YuzdeCubugu etiket={t("opponent.play.thirdsLabel")} parcalar={parca("thirds", ["own", "middle", "final"])} />
            </div>
          </div>
        );
      }}
    </Durum>
  );
}

export function KilitPasorler({ q }) {
  const { t } = useTranslation();
  const f = useFormat();

  return (
    <Durum q={q}>
      {(v) => {
        if (!v.playmakers.length) return <Empty>{t("opponent.play.noPlaymakers")}</Empty>;
        const xa = v.playmakers.some((p) => p.xa != null);
        const th = "py-2 pr-3 text-right font-medium";

        return (
          <div className="overflow-x-auto">
            <Kapsam yapilan={v.based_on.stats} istenen={v.based_on.requested} />
            <table className="w-full min-w-[30rem] text-left text-sm">
              <thead>
                <tr className="border-b border-line-strong text-xs text-muted">
                  <th scope="col" className="py-2 pr-3 font-medium">{t("opponent.play.colPlayer")}</th>
                  <th scope="col" className={th}>{t("opponent.play.colMinutes")}</th>
                  <th scope="col" className={th}>{t("opponent.play.colChances")}</th>
                  <th scope="col" className={th}>{t("opponent.play.colFinalThird")}</th>
                  {xa && <th scope="col" className={th}>{t("opponent.play.colXa")}</th>}
                  <th scope="col" className={th}>{t("opponent.play.colPassPct")}</th>
                  <th scope="col" className="py-2 text-right font-medium">{t("opponent.play.colPassShare")}</th>
                </tr>
              </thead>
              <tbody>
                {v.playmakers.map((p) => (
                  <tr key={p.player_id ?? p.name} className="border-b border-line">
                    <td className="py-2 pr-3"><OyuncuAdi o={p} /></td>
                    <td className="num py-2 pr-3 text-right">{f.sayi(p.minutes)}</td>
                    <td className="num py-2 pr-3 text-right">{f.ondalik(p.chances_created, 2)}</td>
                    <td className="num py-2 pr-3 text-right">{f.ondalik(p.passes_final_third, 1)}</td>
                    {xa && <td className="num py-2 pr-3 text-right">{f.ondalik(p.xa, 2)}</td>}
                    <td className="num py-2 pr-3 text-right">{f.yuzde(p.pass_pct)}</td>
                    <td className="num py-2 text-right">{f.yuzde(p.pass_share)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        );
      }}
    </Durum>
  );
}

export function ZayifHalkalar({ q }) {
  const { t } = useTranslation();
  const f = useFormat();

  return (
    <Durum q={q}>
      {(v) => (
        <div>
          {v.weak_links.length ? (
            <ul className="divide-y divide-line">
              {v.weak_links.map((z) => (
                <li key={z.player_id} className="py-2 text-sm">
                  <span className="font-medium"><OyuncuAdi o={z} /></span>
                  <span className="ml-2 text-xs text-muted">{t(`opponent.play.group.${z.position_group}`)}</span>
                  <span className="block">{t(`opponent.play.signal.${z.signal}`, { pct: z.percentile })}</span>
                  <span className="block text-xs text-muted">{t("opponent.play.seasonMinutes", { minutes: f.sayi(z.season_minutes) })}</span>
                </li>
              ))}
            </ul>
          ) : (
            <Empty>{t("opponent.play.noWeakLinks")}</Empty>
          )}
          <p className="mt-2 text-xs text-muted">{t("opponent.play.weakNote")}</p>
        </div>
      )}
    </Durum>
  );
}
