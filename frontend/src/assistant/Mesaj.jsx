import clsx from "clsx";
import { ThumbsDown, ThumbsUp } from "lucide-react";
import { useState } from "react";
import { useTranslation } from "react-i18next";
import { Link } from "react-router";

const oneriDugme =
  "rounded-sm border border-line px-2.5 py-1 text-left text-sm text-muted hover:border-accent hover:text-text";

// Asistan cevabı (assistant.cevap.cevapla çıktısı): metin, maddeler, sayfa bağlantısı, öneriler, seçenekler
function Cevap({ mesaj, onSor, onSec, onBaglanti }) {
  const { t } = useTranslation();
  const cevap = mesaj.cevap ?? {};

  return (
    <div className="space-y-2">
      {cevap.text && <p className="whitespace-pre-line">{cevap.text}</p>}

      {cevap.items?.length > 0 && (
        <ul className="space-y-1.5 border-l-2 border-line pl-3 text-sm">
          {cevap.items.map((m, i) => (
            <li key={i}>
              {m.link
                ? <Link to={m.link} onClick={onBaglanti} className="font-semibold hover:text-accent">{m.label}</Link>
                : <span className="font-semibold">{m.label}</span>}
              {m.detail && <span className="text-muted"> — {m.detail}</span>}
            </li>
          ))}
        </ul>
      )}

      {cevap.choices?.length > 0 && (
        <div className="flex flex-wrap gap-1.5">
          {cevap.choices.map((c) => (
            <button key={c.id} type="button" className={oneriDugme}
                    onClick={() => onSec(mesaj.soru, { [c.query]: c.id }, c.label)}>
              {c.label}
            </button>
          ))}
        </div>
      )}

      {cevap.link && (
        <Link to={cevap.link} onClick={onBaglanti} className="inline-block text-sm font-semibold text-accent hover:underline">
          {t("assistant.openPage")}
        </Link>
      )}

      {cevap.suggestions?.length > 0 && (
        <div className="flex flex-wrap gap-1.5">
          {cevap.suggestions.map((s) => (
            <button key={s} type="button" className={oneriDugme} onClick={() => onSor(s)}>{s}</button>
          ))}
        </div>
      )}
    </div>
  );
}

const NEDENLER = ["misunderstood", "wrong_number", "incomplete", "other"];
const puanDugme = "grid size-7 place-items-center rounded-sm text-muted hover:bg-panel-2 hover:text-text";

// 👍 hemen kaydedilir. 👎 da hemen kaydedilir; ardından isteğe bağlı neden + not aynı kayda yazılır.
function GeriBildirim({ mesaj, onPuan }) {
  const { t } = useTranslation();
  const [neden, setNeden] = useState(null);
  const [not, setNot] = useState("");
  const [ayrinti, setAyrinti] = useState(false);     // 👎 sonrası neden kutusu açık mı
  const [bitti, setBitti] = useState(false);

  function puan(p) {
    onPuan(mesaj, p);
    setAyrinti(p === -1);
    setBitti(p === 1);
  }

  function gonder(e) {
    e.preventDefault();
    onPuan(mesaj, -1, { reason: neden ?? undefined, note: not.trim() });
    setAyrinti(false);
    setBitti(true);
  }

  return (
    <div className="space-y-2">
      <div className="flex items-center gap-1">
        <button type="button" onClick={() => puan(1)} aria-label={t("assistant.good")} title={t("assistant.good")}
                aria-pressed={mesaj.puan === 1} className={clsx(puanDugme, mesaj.puan === 1 && "text-accent")}>
          <ThumbsUp className="size-3.5" aria-hidden />
        </button>
        <button type="button" onClick={() => puan(-1)} aria-label={t("assistant.bad")} title={t("assistant.bad")}
                aria-pressed={mesaj.puan === -1} className={clsx(puanDugme, mesaj.puan === -1 && "text-warn")}>
          <ThumbsDown className="size-3.5" aria-hidden />
        </button>
        {bitti && <span className="text-xs text-muted">{t("assistant.thanks")}</span>}
      </div>

      {ayrinti && (
        <form onSubmit={gonder} className="space-y-2 rounded-sm border border-line p-2">
          <div className="flex flex-wrap gap-1.5">
            {NEDENLER.map((n) => (
              <button key={n} type="button" onClick={() => setNeden(neden === n ? null : n)} aria-pressed={neden === n}
                      className={clsx("rounded-sm border px-2 py-0.5 text-xs",
                                      neden === n ? "border-accent text-text" : "border-line text-muted hover:text-text")}>
                {t(`assistant.reason.${n}`)}
              </button>
            ))}
          </div>
          <input value={not} onChange={(e) => setNot(e.target.value)} maxLength={500}
                 placeholder={t("assistant.notePlaceholder")} aria-label={t("assistant.notePlaceholder")}
                 className="w-full rounded-sm border border-line bg-bg px-2 py-1 text-sm outline-none focus:border-accent" />
          <button type="submit" className="text-sm font-semibold text-accent hover:underline">{t("assistant.send")}</button>
        </form>
      )}
    </div>
  );
}

export default function Mesaj({ mesaj, onSor, onSec, onTekrar, onBaglanti, onPuan }) {
  const { t } = useTranslation();

  if (mesaj.rol === "kullanici") {
    return (
      <div className="ml-8 rounded-sm bg-accent-soft px-3 py-2">
        <span className="sr-only">{t("assistant.you")}: </span>
        {mesaj.metin}
      </div>
    );
  }

  if (mesaj.rol === "hata") {
    return (
      <div className="flex flex-wrap items-center gap-2 text-sm text-warn">
        {t("assistant.networkError")}
        <button type="button" onClick={onTekrar} className="font-semibold underline hover:text-text">
          {t("assistant.retry")}
        </button>
      </div>
    );
  }

  return (
    <div className="mr-4">
      <span className="sr-only">{t("assistant.title")}: </span>
      <Cevap mesaj={mesaj} onSor={onSor} onSec={onSec} onBaglanti={onBaglanti} />
      {mesaj.logId != null && <div className="mt-2"><GeriBildirim mesaj={mesaj} onPuan={onPuan} /></div>}
    </div>
  );
}
