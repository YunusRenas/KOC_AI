import clsx from "clsx";
import { useTranslation } from "react-i18next";

import { useDomain, useFormat } from "../i18n";
import { BOLGELER, SILUET } from "../lib/vucut";

function Sekil({ s, ...props }) {
  return s.tip === "ellipse"
    ? <ellipse cx={s.cx} cy={s.cy} rx={s.rx} ry={s.ry} {...props} />
    : <rect x={s.x} y={s.y} width={s.w} height={s.h} rx={s.r} {...props} />;
}

function Figur({ gorunum, ozet, secili, onSec }) {
  const { t } = useTranslation();
  const f = useFormat();
  const d = useDomain();

  return (
    <figure className="text-center">
      <svg viewBox="0 0 120 260" className="mx-auto h-64 w-auto" role="group" aria-label={t(`player.bodyMap.${gorunum}`)}>
        <g aria-hidden>
          {SILUET[gorunum].map((s, i) => <Sekil key={i} s={s} fill="var(--line)" opacity={0.45} />)}
        </g>
        {BOLGELER.filter((b) => b.gorunum === gorunum).map((b) => {
          const v = ozet.bolgeler[b.anahtar];
          const ad = d.bodyPart[b.anahtar] ?? b.anahtar;

          if (!v) {
            return <g key={b.anahtar} aria-hidden>{b.sekiller.map((s, i) => <Sekil key={i} s={s} fill="none" />)}</g>;
          }

          // Koyuluk: bu penceredeki en uzun süre kaybedilen bölgeye göre
          const koyuluk = ozet.enCokGun ? 0.25 + 0.75 * (v.gun / ozet.enCokGun) : 0.6;
          const etiket = t("player.bodyMap.region", { region: ad, count: v.adet, days: f.sayi(v.gun) });
          const sec = () => onSec(secili === b.anahtar ? null : b.anahtar);

          return (
            <g key={b.anahtar} role="button" tabIndex={0} aria-label={etiket} aria-pressed={secili === b.anahtar}
               className="cursor-pointer focus:outline-none [&:focus-visible>*]:stroke-accent"
               onClick={sec}
               onKeyDown={(e) => {
                 if (e.key === "Enter" || e.key === " ") {
                   e.preventDefault();
                   sec();
                 }
               }}>
              <title>{etiket}</title>
              {b.sekiller.map((s, i) => (
                <Sekil key={i} s={s} fill="var(--danger)" fillOpacity={koyuluk}
                       stroke={secili === b.anahtar ? "var(--accent)" : "none"} strokeWidth={2} />
              ))}
            </g>
          );
        })}
      </svg>
      <figcaption className="text-xs text-muted">{t(`player.bodyMap.${gorunum}`)}</figcaption>
    </figure>
  );
}

// Sakatlıkların vücut bölgelerine dağılımı; bölgeye tıklayınca liste o bölgeye süzülür
export function BodyMap({ ozet, pencere, onPencere, secili, onSec }) {
  const { t } = useTranslation();

  return (
    <div className="mb-4">
      <div role="radiogroup" aria-label={t("player.bodyMap.window")} className="mb-3 flex flex-wrap gap-2">
        {["3y", "all"].map((p) => (
          <button key={p} type="button" role="radio" aria-checked={pencere === p} onClick={() => onPencere(p)}
                  className={clsx("rounded-sm border px-3 py-1 text-xs",
                                  pencere === p ? "border-accent text-accent" : "border-line hover:border-line-strong")}>
            {t(`player.bodyMap.${p}`)}
          </button>
        ))}
      </div>
      <div className="grid grid-cols-2 gap-2">
        <Figur gorunum="on" ozet={ozet} secili={secili} onSec={onSec} />
        <Figur gorunum="arka" ozet={ozet} secili={secili} onSec={onSec} />
      </div>
      <div className="mt-2 flex flex-wrap items-center justify-between gap-2 text-xs text-muted">
        <span className="flex items-center gap-1.5" aria-hidden>
          {t("player.bodyMap.less")}
          <i className="inline-block h-2 w-16 rounded-full"
             style={{ background: "linear-gradient(to right, color-mix(in srgb, var(--danger) 25%, transparent), var(--danger))" }} />
          {t("player.bodyMap.more")}
        </span>
        {ozet.belirsiz > 0 && <span>{t("player.bodyMap.unspecified", { count: ozet.belirsiz })}</span>}
      </div>
      {Object.keys(ozet.bolgeler).length === 0 && (
        <p className="mt-2 text-xs text-muted">{t("player.bodyMap.none")}</p>
      )}
    </div>
  );
}
